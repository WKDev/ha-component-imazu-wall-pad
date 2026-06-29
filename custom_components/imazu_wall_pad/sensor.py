# 콘센트(0x1f)별 실시간 소비전력을 노출하는 Sensor 플랫폼
"""Sensor platform for Imazu Wall Pad integration."""

import logging

from wp_imazu.packet import ImazuPacket, OutletPacket

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import Platform, UnitOfPower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from . import ImazuGateway, ImazuWallPadConfigEntry
from .const import DOMAIN
from .gateway import EntityData
from .wall_pad import WallPadDevice

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ImazuWallPadConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Initialize Imazu Wall Pad config entry."""
    gateway: ImazuGateway = entry.runtime_data

    @callback
    def async_add_entity(entity_data: EntityData):
        packet = entity_data.packet
        # 개별 콘센트(sub!=0)에 metering 바이트가 있을 때만 전력 센서 생성
        if (
            isinstance(packet, OutletPacket)
            and packet.sub_id != 0
            and len(packet.state_value) >= 3
        ):
            entity_data.device = WPOutletPower(gateway, Platform.SENSOR, packet)
            async_add_entities([entity_data.device])

    entities = gateway.get_platform_entities(Platform.SENSOR)
    for data in entities:
        async_add_entity(data)

    entry.async_on_unload(
        async_dispatcher_connect(
            hass, gateway.entity_add_signal(Platform.SENSOR), async_add_entity
        )
    )


class WPOutletPower(WallPadDevice[OutletPacket], SensorEntity):
    """Representation of a Wall Pad outlet power consumption sensor."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:flash"

    def __init__(
        self, gateway: ImazuGateway, platform: Platform, packet: ImazuPacket
    ) -> None:
        """Set up sensor."""
        super().__init__(gateway, platform, packet)
        # 스위치 엔티티와 device_id가 같아 unique_id/entity_id 충돌 → _power로 분리
        self._attr_should_poll = False
        self._attr_unique_id = f"{self._attr_unique_id}_power"
        self.entity_id = f"{self.entity_id}_power"
        self._attr_name = f"{self._attr_name} Power"

    @property
    def native_value(self) -> int | None:
        """Return power consumption in watts (state[1] high byte, state[2] low byte)."""
        state_value = self.packet.state_value
        if len(state_value) < 3:
            return None
        try:
            return int(state_value[1], 16) * 256 + int(state_value[2], 16)
        except ValueError:
            return None

    async def async_added_to_hass(self) -> None:
        """Register state update callback.

        base는 packet.state(power만)로 비교해 와트만 바뀌면 갱신을 건너뛴다.
        전력 센서는 raw 프레임(hex) 변화 기준으로 갱신해야 한다.
        """

        @callback
        def async_update_packet(packet: ImazuPacket) -> None:
            # 정규화된 aggregate는 전원 1바이트만 남아 metering이 없다.
            # 이런 짧은 프레임은 무시하고 마지막 metering 값을 유지한다
            # (전력값이 "알 수 없음"↔수치로 깜빡이는 것 방지).
            if len(packet.state_value) < 3:
                return
            if self.packet.hex() == packet.hex():
                return
            self.packet = packet
            self.async_write_ha_state()

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{DOMAIN}_{self.gateway.connection_id}_{self.packet.device_id}",
                async_update_packet,
            )
        )
