"""Constants for Condensation Guard."""

DOMAIN = "condensation_guard"
SUBENTRY_ROOM = "room"

CONF_OUTDOOR_TEMPERATURE = "outdoor_temperature"
CONF_OUTDOOR_HUMIDITY = "outdoor_humidity"
CONF_TEMPERATURE = "temperature"
CONF_HUMIDITY = "humidity"
CONF_WINDOW = "window"
CONF_GLAZING = "glazing"
CONF_U_VALUE = "u_value"
CONF_MIN_MARGIN = "min_margin"
CONF_MIN_DRYING = "min_drying"
CONF_HEATING = "heating"
CONF_THERMOSTAT = "thermostat"
CONF_RAISE_1 = "raise_1"
CONF_RAISE_2 = "raise_2"
CONF_MAX_TEMPERATURE = "max_temperature"

# Typical U-values of whole windows in W/(m²K)
GLAZING_U_VALUES = {
    "triple": 1.1,
    "double_new": 1.5,
    "double_1990s": 1.9,
    "double_old": 2.7,
    "single": 5.0,
}
DEFAULT_GLAZING = "double_old"
GLAZING_CUSTOM = "custom"
