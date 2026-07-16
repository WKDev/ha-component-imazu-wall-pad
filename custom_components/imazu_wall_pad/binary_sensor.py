"""Binary Sensor platform for Imazu Wall Pad integration."""

from wp_imazu.packet import AwayPacket, ImazuPacket

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ImazuGateway, ImazuWallPadConfigEntry
from .const import (
    BRAND_NAME,
    DOMAIN,
    EV_STUCK_THRESHOLD_SECONDS,
    MANUFACTURER,
    MODEL,
    SW_VERSION,
)
from .gateway import EntityData
from .wall_pad import WallPadDevice


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ImazuWallPadConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Initialize Imazu Wall Pad config entry."""
    gateway: ImazuGateway = entry.runtime_data

    @callback
    def async_add_entity(entity_data: EntityData):
        if isinstance(entity_data.packet, AwayPacket):
            if "power" in entity_data.packet.state:
                entity_data.device = WPAwayLight(
                    gateway, Platform.BINARY_SENSOR, entity_data.packet
                )
                async_add_entities([entity_data.device])
            elif "valve" in entity_data.packet.state:
                entity_data.device = WPAwayGasValve(
                    gateway, Platform.BINARY_SENSOR, entity_data.packet
                )
                async_add_entities([entity_data.device])

    entities = gateway.get_platform_entities(Platform.BINARY_SENSOR)
    for data in entities:
        async_add_entity(data)

    entry.async_on_unload(
        async_dispatcher_connect(
            hass, gateway.entity_add_signal(Platform.BINARY_SENSOR), async_add_entity
        )
    )

    # EV 호출 래치 고착 감지 센서(디스커버리 없이 상시 노출).
    async_add_entities([WPElevatorStuckBinarySensor(gateway)])


class WPAwayLight(WallPadDevice[AwayPacket], BinarySensorEntity):
    """Representation of a Wall Pad away light."""

    _attr_device_class = BinarySensorDeviceClass.POWER

    def __init__(
        self, gateway: ImazuGateway, platform: Platform, packet: ImazuPacket
    ) -> None:
        """Set up binary_sensor."""
        super().__init__(gateway, platform, packet)

        self._attr_should_poll = False
        connection_id = self.gateway.connection_id

        self.entity_id = (
            f"{str(platform.value)}."
            f"{BRAND_NAME}_{connection_id}_"
            f"{self.packet.name.lower()}_light_{packet.room_id}"
        )
        self._attr_name = f"{BRAND_NAME} {packet.name} Light {packet.room_id}".title()

    @property
    def is_on(self) -> bool:
        """Return true if away light is on."""
        return (
            "power" in self.packet.state
            and self.packet.state["power"] == AwayPacket.Power.ON
        )

    @property
    def icon(self) -> str:
        """Return the icon to use in the frontend, if any."""
        return "mdi:lightbulb-group" if self.is_on else "mdi:lightbulb-group-outline"


class WPAwayGasValve(WallPadDevice[AwayPacket], BinarySensorEntity):
    """Representation of a Wall Pad away gas valve."""

    _attr_device_class = BinarySensorDeviceClass.DOOR

    def __init__(
        self, gateway: ImazuGateway, platform: Platform, packet: ImazuPacket
    ) -> None:
        """Set up binary_sensor."""
        super().__init__(gateway, platform, packet)

        self._attr_should_poll = False
        connection_id = self.gateway.connection_id

        self.entity_id = (
            f"{str(platform.value)}."
            f"{BRAND_NAME}_{connection_id}_"
            f"{self.packet.name.lower()}_gas_{packet.room_id}"
        )
        self._attr_name = f"{BRAND_NAME} {packet.name} Gas {packet.room_id}".title()

    @property
    def is_on(self) -> bool:
        """Return true if gas valve is open."""
        return (
            "valve" in self.packet.state
            and self.packet.state["valve"] == AwayPacket.Valve.OPEN
        )

    @property
    def icon(self) -> str:
        """Return the icon to use in the frontend, if any."""
        return "mdi:valve-open" if self.is_on else "mdi:valve-closed"


class WPElevatorStuckBinarySensor(BinarySensorEntity):
    """On when the EV call has stayed active (06) far longer than a real call.

    A real hall call clears within ~40s once the elevator arrives. If the module
    keeps reporting 06 past the threshold, its call latch is stuck (the entrance
    LED stays lit and further presses do nothing) and needs the panel reset button.
    """

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:elevator-passenger"
    _attr_should_poll = True

    def __init__(self, gateway: ImazuGateway) -> None:
        """Set up the EV stuck-call sensor, grouped under the EV device."""
        self.gateway = gateway
        connection_id = gateway.connection_id
        self.entity_id = f"binary_sensor.{BRAND_NAME}_{connection_id}_ev_stuck"
        self._attr_unique_id = f"{BRAND_NAME}_{connection_id}_ev_stuck"
        self._attr_name = f"{BRAND_NAME.title()} EV 호출 고착"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"ev_{connection_id}")},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=f"{BRAND_NAME} EV".title(),
            sw_version=SW_VERSION,
            via_device=(DOMAIN, connection_id),
        )

    @property
    def available(self) -> bool:
        """Return True if the gateway connection is up."""
        return self.gateway.connected

    @property
    def is_on(self) -> bool:
        """Return True when the EV call has been active past the stuck threshold."""
        return self.gateway.ev_call_stuck_seconds >= EV_STUCK_THRESHOLD_SECONDS
