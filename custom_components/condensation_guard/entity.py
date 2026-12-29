"""Shared base entity: follows the source entities and recalculates."""

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import Event, EventStateChangedData, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_state_change_event

from .const import DOMAIN
from .source import SourceReader


class ClimateEntity(SourceReader, Entity):
    """Entity of a room, or of the outdoor air when no room is given."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, room: ConfigSubentry | None, key: str) -> None:
        """Initialize the entity."""
        self._read_settings(entry, room)
        owner = room.subentry_id if room else entry.entry_id
        if not hasattr(self, "_attr_translation_key"):
            self._attr_translation_key = key
        self._attr_unique_id = f"{owner}_{key}"
        identifiers = {(DOMAIN, owner)}
        if room:
            self._attr_device_info = DeviceInfo(
                identifiers=identifiers, entry_type=DeviceEntryType.SERVICE, name=room.title
            )
        else:
            self._attr_device_info = DeviceInfo(
                identifiers=identifiers, entry_type=DeviceEntryType.SERVICE, translation_key="outdoor"
            )

    async def async_added_to_hass(self) -> None:
        """Start following the source entities."""
        await super().async_added_to_hass()
        self.async_on_remove(async_track_state_change_event(self.hass, self._sources, self._handle_change))
        self._update()

    @callback
    def _handle_change(self, event: Event[EventStateChangedData]) -> None:
        self._update()
        self.async_write_ha_state()

    def _update(self) -> None:
        """Recalculate the state from the source entities."""
        raise NotImplementedError
