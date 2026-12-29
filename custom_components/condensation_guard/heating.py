"""Raise the setpoint of a thermostat while condensation persists and nobody ventilates."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter, TemperatureDeltaConverter

from .calc import raised_setpoint
from .const import (
    CONF_HEATING,
    CONF_MAX_TEMPERATURE,
    CONF_RAISE_1,
    CONF_RAISE_2,
    CONF_THERMOSTAT,
    DOMAIN,
    SUBENTRY_ROOM,
)
from .source import SourceReader

_LOGGER = logging.getLogger(__name__)

WAIT = 3600
RETRY = 300
# Above 0 K, so the heating does not switch back and forth at the limit
RELEASE_MARGIN = 0.3
HEATING_MODES = ("heat", "auto", "heat_cool")


@dataclass
class Raise:
    """A raised setpoint. Stored, so the normal one survives a restart."""

    stage: int
    since: float
    normal: float
    previous: float
    target: float
    confirmed: bool = False


class RaiseStore:
    """The raised setpoints by thermostat."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the store."""
        self._store: Store[dict[str, dict[str, Any]]] = Store(hass, 1, f"{DOMAIN}.heating")
        self.raises: dict[str, Raise] = {}

    async def async_load(self) -> None:
        """Load the raised setpoints."""
        self.raises = {key: Raise(**value) for key, value in (await self._store.async_load() or {}).items()}

    async def async_set(self, thermostat: str, value: Raise | None) -> None:
        """Save immediately: a crash must not turn the raised setpoint into the normal one."""
        if value:
            self.raises[thermostat] = value
        else:
            self.raises.pop(thermostat, None)
        await self._store.async_save({key: asdict(item) for key, item in self.raises.items()})

    async def async_remove(self) -> None:
        """Delete the file."""
        await self._store.async_remove()


class HeatingControl(SourceReader):
    """Watches one thermostat. Without a room it only restores the normal setpoint."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, room: ConfigSubentry | None, thermostat: str, store: RaiseStore
    ) -> None:
        """Initialize the control."""
        self.hass = hass
        self._read_settings(entry, room)
        self._entry = entry
        self._thermostat = thermostat
        self._store = store
        self._busy = False
        self._retry_at = 0.0
        self._below_since: float | None = None
        self._unknown_since: float | None = None
        self.on_change: Callable[[], None] | None = None

    @property
    def raised(self) -> Raise | None:
        """The current raise, if any."""
        return self._store.raises.get(self._thermostat)

    @callback
    def async_start(self) -> None:
        """Follow the sources and the thermostat, and check the waiting times every minute."""
        sources = [*(self._sources if self._room else []), self._thermostat]
        self._entry.async_on_unload(async_track_state_change_event(self.hass, sources, self._handle_event))
        self._entry.async_on_unload(async_track_time_interval(self.hass, self._handle_time, timedelta(minutes=1)))
        self._schedule_check()

    @callback
    def _handle_event(self, event: Event[EventStateChangedData]) -> None:
        self._schedule_check()

    @callback
    def _handle_time(self, now: datetime) -> None:
        self._schedule_check()

    @callback
    def _schedule_check(self) -> None:
        self._entry.async_create_task(self.hass, self._async_check(), "check heating")

    async def _async_check(self) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            await self._async_decide(dt_util.utcnow().timestamp())
        finally:
            self._busy = False

    async def _async_decide(self, now: float) -> None:
        raised = self.raised
        setpoint = self._setpoint()
        margin = self._margin() if self._room else None
        if raised is None:
            if not self._room or margin is None or margin >= 0 or self._window_open():
                self._below_since = None
                return
            self._below_since = self._below_since or now
            if setpoint is not None and now - self._below_since >= WAIT:
                await self._async_raise(1, setpoint, setpoint, now)
            return

        self._below_since = None
        self._unknown_since = None if margin is not None else self._unknown_since or now
        if setpoint is None:
            return
        if await self._async_taken_over(raised, setpoint):
            _LOGGER.debug("%s was changed by someone else, keeping its setpoint", self._thermostat)
            await self._async_store(None)
        elif (
            not self._room
            or self._window_open()
            or (margin is not None and margin > RELEASE_MARGIN)
            or (self._unknown_since is not None and now - self._unknown_since >= WAIT)
        ):
            await self.async_restore()
        elif raised.stage == 1 and margin is not None and now - raised.since >= WAIT:
            await self._async_raise(2, raised.normal, setpoint, now)

    def _setpoint(self) -> float | None:
        """Return the setpoint, or None while the thermostat is off or unavailable."""
        state = self.hass.states.get(self._thermostat)
        if state is None or state.state not in HEATING_MODES:
            return None
        value = state.attributes.get(ATTR_TEMPERATURE)
        return float(value) if isinstance(value, (int, float)) else None

    async def _async_taken_over(self, raised: Raise, setpoint: float) -> bool:
        """Return True if a person or schedule changed the setpoint after the raise."""
        if abs(setpoint - raised.target) < 0.01:
            if not raised.confirmed:
                raised.confirmed = True
                await self._store.async_set(self._thermostat, raised)
            return False
        if raised.confirmed:
            return True
        if setpoint == raised.previous:
            # Battery thermostats may take minutes to report the new setpoint
            return False
        if abs(setpoint - raised.target) <= 0.5:
            # The thermostat rounded the setpoint
            raised.target = setpoint
            raised.confirmed = True
            await self._async_store(raised)
            return False
        return True

    async def _async_raise(self, stage: int, normal: float, setpoint: float, now: float) -> None:
        heating = self._room[CONF_HEATING]
        difference = heating[CONF_RAISE_1] + (heating[CONF_RAISE_2] if stage == 2 else 0)
        unit = self.hass.config.units.temperature_unit
        state = self.hass.states.get(self._thermostat)
        target = raised_setpoint(
            normal,
            TemperatureDeltaConverter.convert(difference, UnitOfTemperature.CELSIUS, unit),
            TemperatureConverter.convert(heating[CONF_MAX_TEMPERATURE], UnitOfTemperature.CELSIUS, unit),
            (state and state.attributes.get("target_temp_step")) or 0.1,
        )
        if target is None or target <= setpoint or now < self._retry_at:
            return
        before = self.raised
        await self._async_store(Raise(stage, now, normal, setpoint, target))
        if not await self._async_write(target):
            await self._async_store(before)

    async def async_restore(self) -> None:
        """Set the normal setpoint again, unless it was changed meanwhile or cannot be set now."""
        raised, setpoint = self.raised, self._setpoint()
        if raised is None or setpoint is None or dt_util.utcnow().timestamp() < self._retry_at:
            return
        if await self._async_taken_over(raised, setpoint) or await self._async_write(raised.normal):
            await self._async_store(None)

    async def _async_store(self, raised: Raise | None) -> None:
        await self._store.async_set(self._thermostat, raised)
        if self.on_change:
            self.on_change()

    async def _async_write(self, temperature: float) -> bool:
        try:
            await self.hass.services.async_call(
                "climate",
                "set_temperature",
                {ATTR_ENTITY_ID: self._thermostat, ATTR_TEMPERATURE: temperature},
                blocking=True,
            )
        except HomeAssistantError as error:
            _LOGGER.warning("Could not set %s to %s: %s", self._thermostat, temperature, error)
            self._retry_at = dt_util.utcnow().timestamp() + RETRY
            return False
        return True


async def async_setup_heating(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, HeatingControl]:
    """Start a control for every room with a thermostat, and finish raises nobody controls any more."""
    store = RaiseStore(hass)
    await store.async_load()
    controls: dict[str, HeatingControl] = {}
    thermostats: set[str] = set()
    for subentry_id, room in entry.subentries.items():
        if room.subentry_type == SUBENTRY_ROOM and (heating := room.data.get(CONF_HEATING)):
            thermostats.add(heating[CONF_THERMOSTAT])
            controls[subentry_id] = HeatingControl(hass, entry, room, heating[CONF_THERMOSTAT], store)
    leftovers = [HeatingControl(hass, entry, None, key, store) for key in store.raises if key not in thermostats]
    for control in (*controls.values(), *leftovers):
        control.async_start()
    return controls


async def async_restore_all(hass: HomeAssistant, entry: ConfigEntry) -> RaiseStore:
    """Restore every normal setpoint, because the integration stops controlling them."""
    store = RaiseStore(hass)
    await store.async_load()
    for thermostat in list(store.raises):
        await HeatingControl(hass, entry, None, thermostat, store).async_restore()
    return store
