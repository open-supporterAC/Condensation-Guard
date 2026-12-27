"""Binary sensor: would ventilating remove humidity."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .calc import ventilation_helps
from .const import SUBENTRY_ROOM
from .entity import ClimateEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Create the binary sensor for every room."""
    for subentry_id, room in entry.subentries.items():
        if room.subentry_type == SUBENTRY_ROOM:
            async_add_entities([VentilationHelps(entry, room)], config_subentry_id=subentry_id)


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
