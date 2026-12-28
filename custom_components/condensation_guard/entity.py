"""Shared base entity: follows source entities and reads their values."""

from dataclasses import asdict
import math

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, STATE_ON, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.unit_conversion import TemperatureConverter

from .calc import Thresholds, factor_from_u_value
from .const import (
    CONF_GLAZING,
    CONF_HUMIDITY,
    CONF_MAX_HUMIDITY,
    CONF_MIN_DRYING,
    CONF_MIN_MARGIN,
    CONF_OUTDOOR_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_TEMPERATURE,
    CONF_U_VALUE,
    CONF_WINDOW,
    DEFAULT_GLAZING,
    DOMAIN,
    GLAZING_U_VALUES,
)

DEFAULT_THRESHOLDS = asdict(Thresholds())


class ClimateEntity(Entity):
    """Entity of a room, or of the outdoor air when no room is given."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, room: ConfigSubentry | None, key: str) -> None:
        """Initialize the entity."""
        self._settings = {**DEFAULT_THRESHOLDS, **entry.data, **entry.options}
        self._room = room.data if room else {}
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
        sources = [self._settings[CONF_OUTDOOR_TEMPERATURE], self._settings[CONF_OUTDOOR_HUMIDITY]]
        sources += [self._room[key] for key in (CONF_TEMPERATURE, CONF_HUMIDITY, CONF_WINDOW) if self._room.get(key)]
        self.async_on_remove(async_track_state_change_event(self.hass, sources, self._handle_change))
        self._update()

    @callback
    def _handle_change(self, event: Event[EventStateChangedData]) -> None:
        self._update()
        self.async_write_ha_state()

    def _update(self) -> None:
        """Recalculate the state from the source entities."""
        raise NotImplementedError

    def _number(self, entity_id: str) -> float | None:
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value if math.isfinite(value) else None

    def _temperature(self, entity_id: str) -> float | None:
        state = self.hass.states.get(entity_id)
        value = self._number(entity_id)
        if state is None or value is None:
            return None
        unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
            return TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        return value

    def _humidity(self, entity_id: str) -> float | None:
        value = self._number(entity_id)
        return value if value is not None and 0 < value <= 100 else None

    def _outdoor(self) -> tuple[float, float] | None:
        temperature = self._temperature(self._settings[CONF_OUTDOOR_TEMPERATURE])
        humidity = self._humidity(self._settings[CONF_OUTDOOR_HUMIDITY])
        return None if temperature is None or humidity is None else (temperature, humidity)

    def _indoor(self) -> tuple[float, float] | None:
        temperature = self._temperature(self._room[CONF_TEMPERATURE])
        humidity = self._humidity(self._room[CONF_HUMIDITY])
        return None if temperature is None or humidity is None else (temperature, humidity)

    def _window_open(self) -> bool:
        """A missing or unavailable contact counts as closed."""
        window = self._room.get(CONF_WINDOW)
        return bool(window) and self.hass.states.is_state(window, STATE_ON)

    @property
    def _factor(self) -> float:
        """The room's own U-value replaces the one of the selected glazing."""
        u_value = self._room.get(CONF_U_VALUE) or GLAZING_U_VALUES[self._room.get(CONF_GLAZING, DEFAULT_GLAZING)]
        return factor_from_u_value(u_value)

    @property
    def _thresholds(self) -> Thresholds:
        """Room values override the global ones."""
        return Thresholds(
            min_margin=self._room.get(CONF_MIN_MARGIN, self._settings[CONF_MIN_MARGIN]),
            max_humidity=self._room.get(CONF_MAX_HUMIDITY, self._settings[CONF_MAX_HUMIDITY]),
            min_drying=self._settings[CONF_MIN_DRYING],
        )
