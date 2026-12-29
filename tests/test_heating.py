"""Raise the setpoint of a simulated thermostat and check every way back to the normal one."""

from collections.abc import Awaitable, Callable
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.condensation_guard.const import DOMAIN
from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError

THERMOSTAT = "climate.bedroom"
RAISED = "binary_sensor.bedroom_heating_raised"
HEATING = {"thermostat": THERMOSTAT, "raise_1": 1, "raise_2": 1, "max_temperature": 22}
ROOM = {
    "name": "Bedroom",
    "temperature": "sensor.in_t",
    "humidity": "sensor.in_h",
    "window": "binary_sensor.window",
    "glazing": "double_old",
    "heating": HEATING,
}
# Relative humidity at 20 °C indoors and 0 °C outdoors
WET, BETWEEN, DRY = 65, 51, 40

type Wait = Callable[[int], Awaitable[None]]


class Thermostat:
    """Takes setpoints like a real climate entity."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Register the service action."""
        self.hass = hass
        self.calls: list[float] = []
        self.fail = False
        self.silent = False
        hass.services.async_register("climate", "set_temperature", self._set)
        self.report(19.5)

    async def _set(self, call: ServiceCall) -> None:
        if self.fail:
            raise HomeAssistantError("no connection")
        self.calls.append(call.data["temperature"])
        if not self.silent:
            self.report(call.data["temperature"])

    def report(self, setpoint: float, mode: str = "heat") -> None:
        """Report a setpoint."""
        self.hass.states.async_set(THERMOSTAT, mode, {"temperature": setpoint, "target_temp_step": 0.5})

    @property
    def setpoint(self) -> float:
        """The reported setpoint."""
        state = self.hass.states.get(THERMOSTAT)
        assert state is not None
        return state.attributes["temperature"]


async def _humidity(hass: HomeAssistant, humidity: float | str) -> None:
    hass.states.async_set("sensor.in_h", str(humidity))
    await hass.async_block_till_done()


async def _window(hass: HomeAssistant, state: str) -> None:
    hass.states.async_set("binary_sensor.window", state)
    await hass.async_block_till_done()


async def _change_room(hass: HomeAssistant, entry: ConfigEntry, heating: dict[str, Any]) -> None:
    room = next(iter(entry.subentries.values()))
    flow = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": "reconfigure", "subentry_id": room.subentry_id}
    )
    result = await hass.config_entries.subentries.async_configure(flow["flow_id"], {**ROOM, "heating": heating})
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()


@pytest.fixture
def thermostat(hass: HomeAssistant) -> Thermostat:
    """Return the simulated thermostat."""
    return Thermostat(hass)


@pytest.fixture
def wait(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> Wait:
    """Return a function that lets minutes pass."""

    async def _wait(minutes: int) -> None:
        for _ in range(minutes):
            freezer.tick(60)
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    return _wait


@pytest.fixture
async def entry(hass: HomeAssistant, thermostat: Thermostat) -> ConfigEntry:
    """Return an entry with one room, its thermostat and condensation at the window."""
    for entity_id, value in (("in_t", 20), ("in_h", WET), ("out_t", 0), ("out_h", 80)):
        hass.states.async_set(f"sensor.{entity_id}", str(value))
    hass.states.async_set("binary_sensor.window", "off")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"outdoor_temperature": "sensor.out_t", "outdoor_humidity": "sensor.out_h"}
    )
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    flow = await hass.config_entries.subentries.async_init((entry.entry_id, "room"), context={"source": "user"})
    await hass.config_entries.subentries.async_configure(flow["flow_id"], ROOM)
    await hass.async_block_till_done()
    return entry


async def test_two_stages_and_release(
    hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait
) -> None:
    """Both stages follow after an hour each; above 0.3 K the normal setpoint returns."""
    await wait(58)
    assert thermostat.calls == []
    assert hass.states.is_state(RAISED, "off")
    await wait(3)
    assert thermostat.calls == [20.5]
    state = hass.states.get(RAISED)
    assert state is not None
    assert state.state == "on"
    assert state.attributes["stage"] == 1
    assert (state.attributes["normal_setpoint"], state.attributes["raised_setpoint"]) == (19.5, 20.5)
    await wait(61)
    assert thermostat.calls == [20.5, 21.5]
    await wait(180)
    assert thermostat.calls == [20.5, 21.5]
    await _humidity(hass, BETWEEN)
    assert thermostat.setpoint == 21.5
    await _humidity(hass, DRY)
    assert thermostat.setpoint == 19.5
    assert hass.states.is_state(RAISED, "off")


async def test_window_restores_and_restarts_the_hour(
    hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait
) -> None:
    """Ventilating restarts the waiting time and ends a raise at once."""
    await wait(50)
    await _window(hass, "on")
    await _window(hass, "off")
    await wait(50)
    assert thermostat.calls == []
    await wait(12)
    assert thermostat.setpoint == 20.5
    await _window(hass, "on")
    assert thermostat.setpoint == 19.5
    await wait(120)
    assert thermostat.calls == [20.5, 19.5]


@pytest.mark.parametrize(
    ("heating", "expected"),
    [({"max_temperature": 21}, [20.5, 21]), ({"max_temperature": 19}, []), ({"raise_1": 2, "raise_2": 0}, [21.5])],
)
async def test_limits(
    hass: HomeAssistant,
    entry: ConfigEntry,
    thermostat: Thermostat,
    wait: Wait,
    heating: dict[str, float],
    expected: list[float],
) -> None:
    """The highest setpoint holds, and the stages are adjustable."""
    await _change_room(hass, entry, {**HEATING, **heating})
    await wait(200)
    assert thermostat.calls == expected


async def test_change_by_user_wins(hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait) -> None:
    """A setpoint changed during the raise is kept."""
    await wait(62)
    thermostat.report(17)
    await hass.async_block_till_done()
    assert hass.states.is_state(RAISED, "off")
    await _window(hass, "on")
    assert thermostat.calls == [20.5]
    assert thermostat.setpoint == 17


async def test_slow_and_rounding_thermostat(
    hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait
) -> None:
    """A late or rounded confirmation is not mistaken for a change by the user."""
    thermostat.silent = True
    await wait(65)
    assert hass.states.is_state(RAISED, "on")
    thermostat.report(20.0)
    await hass.async_block_till_done()
    assert hass.states.is_state(RAISED, "on")
    await _window(hass, "on")
    assert thermostat.calls == [20.5, 19.5]


async def test_thermostat_off_or_failing(
    hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait
) -> None:
    """A thermostat that is off is left alone; a failed action is repeated."""
    thermostat.report(19.5, "off")
    await wait(90)
    assert thermostat.calls == []
    thermostat.fail = True
    thermostat.report(19.5)
    await hass.async_block_till_done()
    assert hass.states.is_state(RAISED, "off")
    thermostat.fail = False
    await wait(7)
    assert thermostat.calls == [20.5]
    thermostat.report(20.5, "off")
    await _window(hass, "on")
    assert thermostat.calls == [20.5]
    thermostat.report(20.5)
    await hass.async_block_till_done()
    assert thermostat.calls == [20.5, 19.5]


async def test_missing_sensor(hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait) -> None:
    """A short outage keeps the raise, a long one ends it."""
    await wait(62)
    await _humidity(hass, "unavailable")
    await wait(30)
    assert thermostat.setpoint == 20.5
    await wait(32)
    assert thermostat.setpoint == 19.5


async def test_survives_reload(hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait) -> None:
    """After a restart the normal setpoint is still known."""
    await wait(62)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.is_state(RAISED, "on")
    await _humidity(hass, DRY)
    assert thermostat.calls == [20.5, 19.5]


@pytest.mark.parametrize("action", ["thermostat", "room", "disable", "remove"])
async def test_no_raise_left_behind(
    hass: HomeAssistant, entry: ConfigEntry, thermostat: Thermostat, wait: Wait, action: str
) -> None:
    """The normal setpoint returns when the option, the room or the integration goes away."""
    await wait(62)
    if action == "thermostat":
        await _change_room(hass, entry, {})
    elif action == "room":
        hass.config_entries.async_remove_subentry(entry, next(iter(entry.subentries)))
    elif action == "disable":
        await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    else:
        await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert thermostat.calls == [20.5, 19.5]
    if action == "thermostat":
        assert hass.states.get(RAISED) is None


async def test_thermostat_belongs_to_one_room(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A second room cannot raise the same thermostat."""
    flow = await hass.config_entries.subentries.async_init((entry.entry_id, "room"), context={"source": "user"})
    result = await hass.config_entries.subentries.async_configure(flow["flow_id"], {**ROOM, "name": "Office"})
    assert result["errors"] == {"base": "thermostat_in_use"}
