"""Set up the integration through its flows and check the resulting states."""

import json
from pathlib import Path
from typing import Any

import pytest

from custom_components.condensation_guard.const import DOMAIN
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import recursive_flatten

OUTDOOR = {"outdoor_temperature": "sensor.out_t", "outdoor_humidity": "sensor.out_h"}
ROOM = {
    "name": "Bedroom",
    "temperature": "sensor.in_t",
    "humidity": "sensor.in_h",
    "window": "binary_sensor.window",
    "factor_preset": "double_old",
}
CLIMATE = "sensor.bedroom_room_climate"
MARGIN = "sensor.bedroom_condensation_margin"


async def _air(hass: HomeAssistant, indoor: tuple[float, float], outdoor: tuple[float, float]) -> None:
    for prefix, (temperature, humidity) in (("in", indoor), ("out", outdoor)):
        hass.states.async_set(f"sensor.{prefix}_t", str(temperature), {"unit_of_measurement": "°C"})
        hass.states.async_set(f"sensor.{prefix}_h", str(humidity), {"unit_of_measurement": "%"})
    await hass.async_block_till_done()


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


async def _add_room(hass: HomeAssistant, entry: ConfigEntry, data: dict[str, Any]) -> Any:
    flow = await hass.config_entries.subentries.async_init((entry.entry_id, "room"), context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM
    result = await hass.config_entries.subentries.async_configure(flow["flow_id"], data)
    await hass.async_block_till_done()
    return result


@pytest.fixture
async def entry(hass: HomeAssistant) -> ConfigEntry:
    """Return the entry of a finished setup with one room."""
    hass.states.async_set("binary_sensor.window", "off")
    await _air(hass, (20, 50), (0, 80))
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OUTDOOR)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.state is ConfigEntryState.LOADED
    assert (await _add_room(hass, entry, ROOM))["type"] is FlowResultType.CREATE_ENTRY
    return entry


async def test_setup_creates_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The room and the outdoor device get their entities; one is disabled by default."""
    assert float(_state(hass, MARGIN)) == pytest.approx(0.74, abs=0.05)
    assert float(_state(hass, "sensor.bedroom_dew_point")) == pytest.approx(9.26, abs=0.05)
    assert float(_state(hass, "sensor.bedroom_absolute_humidity")) == pytest.approx(8.6, abs=0.1)
    assert float(_state(hass, "sensor.outdoor_dew_point")) == pytest.approx(-3.0, abs=0.2)
    assert float(_state(hass, "sensor.outdoor_absolute_humidity")) == pytest.approx(3.9, abs=0.1)
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert [e.domain for e in entities if e.disabled_by] == ["binary_sensor"]


@pytest.mark.parametrize(
    ("indoor", "outdoor", "expected"),
    [
        ((20, 40), (0, 80), "ok"),
        ((20, 50), (0, 80), "ventilate"),
        ((20, 65), (0, 80), "condensation"),
        ((20, 80), (19, 95), "humid_ventilation_useless"),
        ((20, 90), (19, 95), "risk_ventilation_useless"),
    ],
)
async def test_assessment(
    hass: HomeAssistant,
    entry: ConfigEntry,
    indoor: tuple[float, float],
    outdoor: tuple[float, float],
    expected: str,
) -> None:
    """The assessment follows the sensors."""
    await _air(hass, indoor, outdoor)
    assert _state(hass, CLIMATE) == expected


async def test_window_and_missing_sensor(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """An open window wins; a missing sensor makes the room unavailable until it returns."""
    hass.states.async_set("binary_sensor.window", "on")
    await hass.async_block_till_done()
    assert _state(hass, CLIMATE) == "ventilating"
    hass.states.async_set("binary_sensor.window", "unavailable")
    hass.states.async_set("sensor.out_t", "unavailable")
    await hass.async_block_till_done()
    assert _state(hass, CLIMATE) == "unavailable"
    await _air(hass, (20, 40), (0, 80))
    assert _state(hass, CLIMATE) == "ok"


async def test_custom_factor_and_room_threshold(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A custom factor is required when selected, and changing a room keeps its entities."""
    subentry_id = next(iter(entry.subentries))
    flow = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": "reconfigure", "subentry_id": subentry_id}
    )
    result = await hass.config_entries.subentries.async_configure(flow["flow_id"], {**ROOM, "factor_preset": "custom"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]
    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"], {**ROOM, "factor_preset": "custom", "factor_custom": 0.4, "min_margin": 3}
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert float(_state(hass, MARGIN)) == pytest.approx(2.74, abs=0.05)
    assert _state(hass, CLIMATE) == "ventilate"


async def test_options_and_unload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Global thresholds apply immediately, and the entry unloads cleanly."""
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"min_margin": 0.5, "max_humidity": 55, "min_drying": 1}
    )
    await hass.async_block_till_done()
    assert _state(hass, CLIMATE) == "ok"
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_translations_have_the_same_keys() -> None:
    """German and English cover the same texts."""
    folder = Path(__file__).parent.parent / "custom_components" / DOMAIN / "translations"
    keys = [
        set(recursive_flatten("", json.loads((folder / f).read_text(encoding="utf-8")))) for f in ("de.json", "en.json")
    ]
    assert keys[0] == keys[1]
