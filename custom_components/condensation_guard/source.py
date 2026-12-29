"""Read the source entities of a room and the outdoor air."""

from collections.abc import Mapping
from dataclasses import asdict
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, STATE_ON, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_conversion import TemperatureConverter

from .calc import Thresholds, condensation_margin, factor_from_u_value
from .const import (
    CONF_GLAZING,
    CONF_HUMIDITY,
    CONF_MIN_DRYING,
    CONF_MIN_MARGIN,
    CONF_OUTDOOR_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_TEMPERATURE,
    CONF_U_VALUE,
    CONF_WINDOW,
    DEFAULT_GLAZING,
    GLAZING_U_VALUES,
)

DEFAULT_THRESHOLDS = asdict(Thresholds())


class SourceReader:
    """Reads the values of a room, or of the outdoor air when no room is given."""

    hass: HomeAssistant
    _settings: Mapping[str, Any]
    _room: Mapping[str, Any]

    def _read_settings(self, entry: ConfigEntry, room: ConfigSubentry | None) -> None:
        self._settings = {**DEFAULT_THRESHOLDS, **entry.data, **entry.options}
        self._room = room.data if room else {}

    @property
    def _sources(self) -> list[str]:
        """The entities to follow."""
        sources = [self._settings[CONF_OUTDOOR_TEMPERATURE], self._settings[CONF_OUTDOOR_HUMIDITY]]
        return sources + [
            self._room[key] for key in (CONF_TEMPERATURE, CONF_HUMIDITY, CONF_WINDOW) if self._room.get(key)
        ]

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

    def _margin(self) -> float | None:
        indoor, outdoor = self._indoor(), self._outdoor()
        return condensation_margin(*indoor, outdoor[0], self._factor) if indoor and outdoor else None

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
            min_drying=self._settings[CONF_MIN_DRYING],
        )
