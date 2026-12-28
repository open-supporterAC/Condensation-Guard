"""Set up the integration through its flows and check the resulting states."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.condensation_guard import CARD_FILE, CARD_URL, async_setup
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
    "glazing": "double_old",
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
    assert float(_state(hass, MARGIN)) == pytest.approx(0.54, abs=0.05)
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


async def test_card_attributes(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The dashboard card finds the source sensors and the threshold of the room."""
    state = hass.states.get(CLIMATE)
    assert state is not None
    assert state.attributes["temperature_entity"] == "sensor.in_t"
    assert state.attributes["humidity_entity"] == "sensor.in_h"
    assert state.attributes["outdoor_temperature_entity"] == "sensor.out_t"
    assert state.attributes["outdoor_humidity_entity"] == "sensor.out_h"
    assert state.attributes["min_margin"] == 1.5


async def test_card_is_registered(hass: HomeAssistant) -> None:
    """The card file exists and is loaded by the frontend."""
    hass.config.components.add("frontend")
    hass.http = Mock(async_register_static_paths=AsyncMock())
    with patch("custom_components.condensation_guard.add_extra_js_url") as add_url:
        assert await async_setup(hass, {})
    path = hass.http.async_register_static_paths.call_args.args[0][0]
    assert (path.url_path, path.path) == (CARD_URL, str(CARD_FILE))
    assert add_url.call_args.args[1].startswith(f"{CARD_URL}?v=")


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


async def test_own_u_value_and_room_threshold(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """An own U-value needs its selection, and changing a room keeps its entities."""
    subentry_id = next(iter(entry.subentries))
    flow = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": "reconfigure", "subentry_id": subentry_id}
    )
    for wrong, error in (
        ({"glazing": "custom"}, "u_value_missing"),
        ({"u_value": 2.0}, "u_value_not_selected"),
    ):
        result = await hass.config_entries.subentries.async_configure(flow["flow_id"], {**ROOM, **wrong})
        assert result["errors"] == {"u_value": error}
    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"], {**ROOM, "glazing": "custom", "u_value": 2.0, "min_margin": 3}
    )
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert float(_state(hass, MARGIN)) == pytest.approx(2.68, abs=0.05)
    assert _state(hass, CLIMATE) == "ventilate"


async def test_typical_value_replaces_own_u_value(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A room stored with an own U-value shows that selection; a typical value then removes it."""
    room = next(iter(entry.subentries.values()))
    hass.config_entries.async_update_subentry(entry, room, data={**room.data, "u_value": 2.0})
    await hass.async_block_till_done()
    flow = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": "reconfigure", "subentry_id": room.subentry_id}
    )
    suggested = {str(key): (key.description or {}).get("suggested_value") for key in flow["data_schema"].schema}
    assert (suggested["glazing"], suggested["u_value"]) == ("custom", 2.0)
    await hass.config_entries.subentries.async_configure(flow["flow_id"], {**ROOM, "u_value": 2.0})
    await hass.async_block_till_done()
    assert "u_value" not in entry.subentries[room.subentry_id].data
    assert float(_state(hass, MARGIN)) == pytest.approx(0.54, abs=0.05)


async def test_room_shows_and_follows_global_thresholds(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The form shows the global values; saved unchanged, they are not stored in the room."""
    flow = await hass.config_entries.subentries.async_init((entry.entry_id, "room"), context={"source": "user"})
    suggested = {str(key): (key.description or {}).get("suggested_value") for key in flow["data_schema"].schema}
    assert (suggested["min_margin"], suggested["max_humidity"]) == (1.5, 60)
    assert flow["description_placeholders"] == {"min_margin": "1.5", "max_humidity": "60"}
    await hass.config_entries.subentries.async_configure(
        flow["flow_id"], {**ROOM, "name": "Office", "min_margin": 1.5, "max_humidity": 65}
    )
    await hass.async_block_till_done()
    office = next(room for room in entry.subentries.values() if room.title == "Office")
    assert "min_margin" not in office.data
    assert office.data["max_humidity"] == 65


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
