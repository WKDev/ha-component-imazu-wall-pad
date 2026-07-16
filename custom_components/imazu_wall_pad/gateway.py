"""Gateway of Wall Pad."""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass

from wp_imazu.packet import (
    AwayPacket,
    GasPacket,
    ImazuPacket,
    LightPacket,
    DimmingPacket,
    OutletPacket,
    FanPacket,
    ThermostatPacket,
    parse_packet,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, restore_state
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity import Entity

from .const import (
    CONF_CONNECTION_TYPE,
    CONF_DEVICE,
    CONNECTION_SERIAL,
    CONNECTION_TCP,
    DEFAULT_BAUDRATE,
    DEFAULT_PORT,
    DOMAIN,
    EV_STATE_CALLING,
    PACKET,
)
from .helper import connection_to_id

_LOGGER = logging.getLogger(__name__)


@dataclass
class EntityData:
    """Data for a packet and device."""

    packet: ImazuPacket
    device: Entity | None = None


@dataclass
class PlatformData:
    """Platform entities Data."""

    entities: dict[str, EntityData]


def _parse_platforms(packet: ImazuPacket) -> list[Platform]:
    """Parse packet to platforms (a packet may feed more than one platform)."""
    # This platform will be added later.
    if isinstance(packet, AwayPacket):
        return [Platform.BINARY_SENSOR]
    if isinstance(packet, GasPacket):
        return [Platform.SWITCH]
    if isinstance(packet, OutletPacket):
        # 콘센트는 on/off 스위치 + 실시간 소비전력 센서 둘 다 노출
        return [Platform.SWITCH, Platform.SENSOR]
    if isinstance(packet, ThermostatPacket):
        return [Platform.CLIMATE]
    if isinstance(packet, (LightPacket, DimmingPacket)):
        return [Platform.LIGHT]
    if isinstance(packet, FanPacket):
        return [Platform.FAN]
    raise NotImplementedError()


class ImazuGateway:
    """Manages a single Imazu gateway."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize Imazu gateway."""
        self._hass = hass
        self._entry = entry
        self._platforms: dict[Platform, PlatformData] = defaultdict(
            lambda: PlatformData({})
        )

        # Determine connection type and create appropriate client. Entries created
        # before CONF_CONNECTION_TYPE existed won't have it, so fall back to
        # inferring from the stored data (a host means TCP, otherwise serial).
        self._connection_type = entry.data.get(CONF_CONNECTION_TYPE)
        if self._connection_type is None:
            self._connection_type = (
                CONNECTION_TCP if CONF_HOST in entry.data else CONNECTION_SERIAL
            )

        if self._connection_type == CONNECTION_SERIAL:
            self.device: str = entry.data[CONF_DEVICE]
            self.host: str | None = None
            self.port: int | None = None
            self._connection_id = connection_to_id(
                self._connection_type, None, self.device
            )

            from .serial_client import SerialClient

            self._client = SerialClient(self.device, DEFAULT_BAUDRATE)
        else:
            # TCP connection (e.g. EW11 RS485-to-WiFi bridge). Reuse SerialClient
            # so the gap-aware send / ack / retry logic applies over TCP too.
            self.host = entry.data[CONF_HOST]
            self.port = entry.data.get(CONF_PORT, DEFAULT_PORT)
            self.device = None
            self._connection_id = connection_to_id(
                self._connection_type, self.host, None
            )

            from .serial_client import SerialClient

            self._client = SerialClient(f"tcp://{self.host}:{self.port}")

        self._client.async_packet_handler = self._async_packet_handler
        self._client.async_ev_status_handler = self._async_ev_status_handler

        # EV 호출-고착 추적: 06(호출활성)이 시작된 monotonic 시각. 06이 아니면 None.
        self._ev_call_started: float | None = None

    @property
    def connection_id(self) -> str:
        """Return the connection identifier."""
        return self._connection_id

    def entity_add_signal(self, platform: Platform) -> str:
        """Return a signal for the dispatch of a device update."""
        return f"{DOMAIN}_{self._connection_id}_{str(platform.value)}"

    async def _async_get_entity_last_packet(self, entity_id: str) -> list[ImazuPacket]:
        """Get packet data stored for an entity, if any."""
        data = restore_state.async_get(self._hass)
        if (state := data.last_states.get(entity_id, None)) is None:
            return []
        if not state.extra_data:
            return []
        if (packet := state.extra_data.as_dict().get(PACKET, None)) is None:
            return []
        return parse_packet(packet)

    def _set_entity_packet(self, platform: Platform, packet: ImazuPacket) -> EntityData:
        """Get platform entity data."""
        data = self._platforms[platform]

        if (entity := data.entities.get(packet.device_id, None)) is None:
            entity = EntityData(packet)
            data.entities[packet.device_id] = entity
        else:
            entity.packet = packet
        return entity

    async def async_load_entity_registry(self) -> None:
        """Get entity registry and put packet data to platform entities."""
        entity_registry = er.async_get(self._hass)
        entities = er.async_entries_for_config_entry(
            entity_registry, self._entry.entry_id
        )
        for entity in entities:
            imazu_packets = await self._async_get_entity_last_packet(entity.entity_id)
            for last_packet in imazu_packets:
                await self._async_packet_handler(last_packet)

    def get_platform_entities(self, platform: Platform) -> list[EntityData]:
        """Add platform entities."""
        data = self._platforms[platform]
        return list(data.entities.values())

    async def _async_packet_handler(self, packet: ImazuPacket) -> None:
        """Client packet handler."""
        try:
            has_existing = False
            for platform in _parse_platforms(packet):
                entity_data = self._set_entity_packet(platform, packet)
                if entity_data.device:
                    has_existing = True
                else:
                    async_dispatcher_send(
                        self._hass, self.entity_add_signal(platform), entity_data
                    )
            # 기존 엔티티 업데이트는 device_id 시그널로 한 번만(구독자가 모두 수신)
            if has_existing:
                async_dispatcher_send(
                    self._hass,
                    f"{DOMAIN}_{self._connection_id}_{packet.device_id}",
                    packet,
                )
        except NotImplementedError:
            _LOGGER.warning("This device is not supported, %s", packet.description())

    async def _async_ev_status_handler(self, state: int) -> None:
        """Track how long the EV call has stayed active (06) to detect a stuck latch."""
        if state == EV_STATE_CALLING:
            if self._ev_call_started is None:
                self._ev_call_started = time.monotonic()
        else:
            self._ev_call_started = None

    @property
    def ev_call_stuck_seconds(self) -> float:
        """Seconds the EV call has been continuously active (0 if idle)."""
        if self._ev_call_started is None:
            return 0.0
        return time.monotonic() - self._ev_call_started

    @property
    def connected(self) -> bool:
        """Return True if socket is connected."""
        return self._client.connected

    async def async_connect(self) -> bool:
        """Connect."""
        return await self._client.async_connect()

    async def async_send(self, packet: bytes):
        """Socket send packet."""
        await self._client.async_send(packet)

    async def async_send_wait(self, packet: bytes):
        """Socket send packet and wait response."""
        await self._client.async_send_wait(packet)

    async def async_close(self) -> None:
        """Close Gateway."""
        self._client.disconnect()
        self._platforms.clear()
