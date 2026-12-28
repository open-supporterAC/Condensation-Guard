"""Pure climate calculations without any Home Assistant dependency."""

from dataclasses import dataclass
from enum import StrEnum
import math

MAGNUS_A = 17.62
MAGNUS_B = 243.12
MAGNUS_C = 6.112


class Assessment(StrEnum):
    """Climate assessment of a room."""

    OK = "ok"
    VENTILATE = "ventilate"
    RISK_VENTILATION_USELESS = "risk_ventilation_useless"
    HUMID_VENTILATION_USELESS = "humid_ventilation_useless"
    CONDENSATION = "condensation"
    VENTILATING = "ventilating"


@dataclass(frozen=True)
class Thresholds:
    """Limits that trigger a ventilation recommendation."""

    min_margin: float = 1.5
    max_humidity: float = 60.0
    min_drying: float = 1.0


def _vapour_pressure(temperature: float, humidity: float) -> float:
    """Return the water vapour pressure in hPa (Magnus formula)."""
    return humidity / 100 * MAGNUS_C * math.exp(MAGNUS_A * temperature / (MAGNUS_B + temperature))


def dew_point(temperature: float, humidity: float) -> float:
    """Return the dew point in °C. Humidity must be above 0."""
    gamma = math.log(_vapour_pressure(temperature, humidity) / MAGNUS_C)
    return MAGNUS_B * gamma / (MAGNUS_A - gamma)


def absolute_humidity(temperature: float, humidity: float) -> float:
    """Return the absolute humidity in g/m³."""
    return 216.7 * _vapour_pressure(temperature, humidity) / (273.15 + temperature)


def condensation_margin(inside: float, humidity: float, outside: float, factor: float) -> float:
    """
    Return the distance of the coldest spot to the dew point in K.

    factor is the window/insulation factor, lower is better like a U-value:
    0 means the spot is as warm as the room, 1 as cold as outside.
    """
    # In summer the outside is warmer; the coldest spot is then never warmer than the room
    surface = min(inside, inside - factor * (inside - outside))
    return surface - dew_point(inside, humidity)


def factor_from_u_value(u_value: float) -> float:
    """
    Return the window/insulation factor for a window U-value in W/(m²K).

    A U-value assumes an indoor surface resistance of 0.13 m²K/W (middle of the pane).
    The coldest spot at the edge gets less warm air, so 0.25 m²K/W is used for it instead.
    """
    return 0.25 / (1 / u_value - 0.13 + 0.25)


def ventilation_helps(
    inside: float,
    inside_humidity: float,
    outside: float,
    outside_humidity: float,
    min_drying: float,
) -> bool:
    """Return True if the outside air is absolutely drier by at least min_drying g/m³."""
    difference = absolute_humidity(inside, inside_humidity) - absolute_humidity(outside, outside_humidity)
    return difference >= min_drying


def assess(
    *,
    margin: float,
    humidity: float,
    helps: bool,
    window_open: bool,
    thresholds: Thresholds,
) -> Assessment:
    """Return the assessment of a room. The first matching state wins."""
    if window_open:
        return Assessment.VENTILATING
    if margin <= 0:
        return Assessment.CONDENSATION
    near_dew_point = margin < thresholds.min_margin
    if not near_dew_point and humidity <= thresholds.max_humidity:
        return Assessment.OK
    if helps:
        return Assessment.VENTILATE
    return Assessment.RISK_VENTILATION_USELESS if near_dew_point else Assessment.HUMID_VENTILATION_USELESS
