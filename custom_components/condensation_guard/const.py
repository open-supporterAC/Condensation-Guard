"""Constants for Condensation Guard."""

DOMAIN = "condensation_guard"
SUBENTRY_ROOM = "room"

CONF_OUTDOOR_TEMPERATURE = "outdoor_temperature"
CONF_OUTDOOR_HUMIDITY = "outdoor_humidity"
CONF_TEMPERATURE = "temperature"
CONF_HUMIDITY = "humidity"
CONF_WINDOW = "window"
CONF_FACTOR_PRESET = "factor_preset"
CONF_FACTOR_CUSTOM = "factor_custom"
CONF_MIN_MARGIN = "min_margin"
CONF_MAX_HUMIDITY = "max_humidity"
CONF_MIN_DRYING = "min_drying"

# Starting values, to be calibrated per room
FACTOR_PRESETS = {
    "triple": 0.25,
    "double_new": 0.35,
    "double_old": 0.5,
    "single": 0.7,
}
FACTOR_CUSTOM_PRESET = "custom"
DEFAULT_FACTOR_PRESET = "double_old"
