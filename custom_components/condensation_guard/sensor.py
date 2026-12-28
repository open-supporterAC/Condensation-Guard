"""Sensors: room climate, condensation margin, dew point and absolute humidity."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import UnitOfDensity, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .calc import Assessment, absolute_humidity, assess, condensation_margin, dew_point, ventilation_helps
from .const import (
    CONF_HUMIDITY,
    CONF_MIN_MARGIN,
    CONF_OUTDOOR_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_TEMPERATURE,
    SUBENTRY_ROOM,
)
from .entity import ClimateEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Create the sensors for the outdoor air and every room."""
    async_add_entities([DewPointSensor(entry, None), AbsoluteHumiditySensor(entry, None)])
    for subentry_id, room in entry.subentries.items():
        if room.subentry_type != SUBENTRY_ROOM:
            continue
        async_add_entities(
            [
                RoomClimateSensor(entry, room),
                MarginSensor(entry, room),
                DewPointSensor(entry, room),
                AbsoluteHumiditySensor(entry, room),
            ],
            config_subentry_id=subentry_id,
        )


class MeasurementSensor(ClimateEntity, SensorEntity):
    """A calculated measurement."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    key: str

    def __init__(self, entry: ConfigEntry, room: ConfigSubentry | None) -> None:
        """Initialize the sensor."""
        super().__init__(entry, room, self.key)

    def _air(self) -> tuple[float, float] | None:
        return self._indoor() if self._room else self._outdoor()


class DewPointSensor(MeasurementSensor):
    """Dew point of the air."""

    key = "dew_point"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def _update(self) -> None:
        air = self._air()
        self._attr_available = air is not None
        if air:
            self._attr_native_value = round(dew_point(*air), 2)


class AbsoluteHumiditySensor(MeasurementSensor):
    """Water content of the air."""

    # No translation key: the device class already provides the translated name
    key = "absolute_humidity"
    _attr_translation_key = None
    _attr_device_class = SensorDeviceClass.ABSOLUTE_HUMIDITY
    _attr_native_unit_of_measurement = UnitOfDensity.GRAMS_PER_CUBIC_METER

    def _update(self) -> None:
        air = self._air()
        self._attr_available = air is not None
        if air:
            self._attr_native_value = round(absolute_humidity(*air), 2)


class MarginSensor(MeasurementSensor):
    """Distance of the coldest spot to the dew point."""

    key = "condensation_margin"
    # A difference, which must not be converted like a temperature
    _attr_device_class = SensorDeviceClass.TEMPERATURE_DELTA
    _attr_native_unit_of_measurement = UnitOfTemperature.KELVIN

    def _update(self) -> None:
        indoor, outdoor = self._indoor(), self._outdoor()
        self._attr_available = indoor is not None and outdoor is not None
        if indoor and outdoor:
            self._attr_native_value = round(condensation_margin(*indoor, outdoor[0], self._factor), 2)


class RoomClimateSensor(ClimateEntity, SensorEntity):
    """Clear assessment of the room climate."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [state.value for state in Assessment]
    # Settings for the dashboard card, not worth a history
    _unrecorded_attributes = frozenset(
        {
            "temperature_entity",
            "humidity_entity",
            "outdoor_temperature_entity",
            "outdoor_humidity_entity",
            CONF_MIN_MARGIN,
        }
    )

    def __init__(self, entry: ConfigEntry, room: ConfigSubentry) -> None:
        """Initialize the sensor."""
        super().__init__(entry, room, "room_climate")
        self._attr_extra_state_attributes = {
            "temperature_entity": self._room[CONF_TEMPERATURE],
            "humidity_entity": self._room[CONF_HUMIDITY],
            "outdoor_temperature_entity": self._settings[CONF_OUTDOOR_TEMPERATURE],
            "outdoor_humidity_entity": self._settings[CONF_OUTDOOR_HUMIDITY],
            CONF_MIN_MARGIN: self._thresholds.min_margin,
        }

    def _update(self) -> None:
        indoor, outdoor = self._indoor(), self._outdoor()
        # An open window is reported even while sensor values are missing
        window_open = self._window_open()
        self._attr_available = window_open or (indoor is not None and outdoor is not None)
        if window_open:
            self._attr_native_value = Assessment.VENTILATING.value
        elif indoor and outdoor:
            thresholds = self._thresholds
            self._attr_native_value = assess(
                margin=condensation_margin(*indoor, outdoor[0], self._factor),
                humidity=indoor[1],
                helps=ventilation_helps(*indoor, *outdoor, thresholds.min_drying),
                window_open=False,
                thresholds=thresholds,
            ).value
