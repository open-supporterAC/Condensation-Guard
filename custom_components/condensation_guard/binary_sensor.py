"""Binary sensors: would ventilating remove humidity, and is the heating raised."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .calc import ventilation_helps
from .const import DOMAIN, SUBENTRY_ROOM
from .entity import ClimateEntity
from .heating import HeatingControl

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Create the binary sensors for every room."""
    registry = er.async_get(hass)
    for subentry_id, room in entry.subentries.items():
        if room.subentry_type != SUBENTRY_ROOM:
            continue
        async_add_entities([VentilationHelps(entry, room)], config_subentry_id=subentry_id)
        if control := entry.runtime_data.get(subentry_id):
            async_add_entities([HeatingRaised(entry, room, control)], config_subentry_id=subentry_id)
        elif entity_id := registry.async_get_entity_id("binary_sensor", DOMAIN, f"{subentry_id}_heating_raised"):
            registry.async_remove(entity_id)


class VentilationHelps(ClimateEntity, BinarySensorEntity):
    """On if the outside air is drier than the room air. Disabled by default, the assessment covers it."""

    _attr_entity_registry_enabled_default = False

    def __init__(self, entry: ConfigEntry, room: ConfigSubentry) -> None:
        """Initialize the binary sensor."""
        super().__init__(entry, room, "ventilation_helps")

    def _update(self) -> None:
        indoor, outdoor = self._indoor(), self._outdoor()
        self._attr_available = indoor is not None and outdoor is not None
        if indoor and outdoor:
            self._attr_is_on = ventilation_helps(*indoor, *outdoor, self._thresholds.min_drying)


class HeatingRaised(ClimateEntity, BinarySensorEntity):
    """On while the setpoint of the thermostat is raised. Only exists with a thermostat."""

    def __init__(self, entry: ConfigEntry, room: ConfigSubentry, control: HeatingControl) -> None:
        """Initialize the binary sensor."""
        super().__init__(entry, room, "heating_raised")
        self._control = control

    async def async_added_to_hass(self) -> None:
        """Also follow the control."""
        await super().async_added_to_hass()
        self._control.on_change = self._handle_control
        self.async_on_remove(self._stop_following)

    def _stop_following(self) -> None:
        self._control.on_change = None

    def _handle_control(self) -> None:
        self._update()
        self.async_write_ha_state()

    def _update(self) -> None:
        raised = self._control.raised
        self._attr_is_on = raised is not None
        self._attr_extra_state_attributes = (
            {"stage": raised.stage, "normal_setpoint": raised.normal, "raised_setpoint": raised.target}
            if raised
            else {}
        )
