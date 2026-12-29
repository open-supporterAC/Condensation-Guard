"""Config flow: outdoor sensors once, then one subentry per room."""

from collections.abc import Mapping
from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from .calc import Thresholds
from .const import (
    CONF_GLAZING,
    CONF_HEATING,
    CONF_HUMIDITY,
    CONF_MAX_TEMPERATURE,
    CONF_MIN_DRYING,
    CONF_MIN_MARGIN,
    CONF_OUTDOOR_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_RAISE_1,
    CONF_RAISE_2,
    CONF_TEMPERATURE,
    CONF_THERMOSTAT,
    CONF_U_VALUE,
    CONF_WINDOW,
    DEFAULT_GLAZING,
    DOMAIN,
    GLAZING_CUSTOM,
    GLAZING_U_VALUES,
    SUBENTRY_ROOM,
)

CONF_NAME = "name"


def _sensor(device_class: str) -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor", device_class=device_class))


def _number(minimum: float, maximum: float, step: float, unit: str | None = None) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(min=minimum, max=maximum, step=step, mode=selector.NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _outdoor_schema() -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(CONF_OUTDOOR_TEMPERATURE): _sensor("temperature"),
            probatio.Required(CONF_OUTDOOR_HUMIDITY): _sensor("humidity"),
        }
    )


def _threshold_schema() -> probatio.Schema:
    defaults = Thresholds()
    return probatio.Schema(
        {
            probatio.Required(CONF_MIN_MARGIN, default=defaults.min_margin): _number(0, 10, 0.1, "K"),
            probatio.Required(CONF_MIN_DRYING, default=defaults.min_drying): _number(0, 5, 0.1, "g/m³"),
        }
    )


def _room_schema(*, heating: bool) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(CONF_NAME): selector.TextSelector(),
            probatio.Required(CONF_TEMPERATURE): _sensor("temperature"),
            probatio.Required(CONF_HUMIDITY): _sensor("humidity"),
            probatio.Optional(CONF_WINDOW): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
            probatio.Required(CONF_GLAZING, default=DEFAULT_GLAZING): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[*GLAZING_U_VALUES, GLAZING_CUSTOM],
                    translation_key=CONF_GLAZING,
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
            probatio.Optional(CONF_U_VALUE): _number(0.5, 6, 0.01, "W/(m²K)"),
            probatio.Optional(CONF_MIN_MARGIN): _number(0, 10, 0.1, "K"),
            probatio.Required(CONF_HEATING): section(
                probatio.Schema(
                    {
                        probatio.Optional(CONF_THERMOSTAT): selector.EntitySelector(
                            selector.EntitySelectorConfig(domain="climate")
                        ),
                        probatio.Required(CONF_RAISE_1, default=1): _number(0.5, 3, 0.5, "°C"),
                        probatio.Required(CONF_RAISE_2, default=1): _number(0, 3, 0.5, "°C"),
                        probatio.Required(CONF_MAX_TEMPERATURE, default=22): _number(15, 28, 0.5, "°C"),
                    }
                ),
                {"collapsed": not heating},
            ),
        }
    )


class CondensationGuardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the outdoor sensors. The thresholds start with their defaults."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the initial step."""
        if user_input is not None:
            return self.async_create_entry(title="Condensation Guard", data=user_input)
        return self.async_show_form(step_id="user", data_schema=_outdoor_schema())

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the outdoor sensors."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            # The update listener reloads the entry
            return self.async_update_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(_outdoor_schema(), entry.data),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return CondensationGuardOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the supported subentries."""
        return {SUBENTRY_ROOM: RoomSubentryFlow}


class CondensationGuardOptionsFlow(OptionsFlow):
    """Change the global thresholds."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the options form."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(_threshold_schema(), self.config_entry.options),
        )


class RoomSubentryFlow(ConfigSubentryFlow):
    """Add or change a room."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Add a room."""
        errors = self._validate(user_input, None)
        if user_input is not None and not errors:
            data = self._room_data(user_input)
            return self.async_create_entry(title=data.pop(CONF_NAME), data=data)
        return self._show_room_form("user", user_input or {}, errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Change an existing room."""
        subentry = self._get_reconfigure_subentry()
        stored = dict(subentry.data)
        if CONF_U_VALUE in stored:
            stored[CONF_GLAZING] = GLAZING_CUSTOM
        errors = self._validate(user_input, subentry)
        if user_input is not None and not errors:
            data = self._room_data(user_input)
            return self.async_update_and_abort(self._get_entry(), subentry, title=data.pop(CONF_NAME), data=data)
        return self._show_room_form("reconfigure", user_input or {**stored, CONF_NAME: subentry.title}, errors)

    def _show_room_form(self, step_id: str, suggested: Mapping[str, Any], errors: dict[str, str]) -> SubentryFlowResult:
        """Show the form, with the global thresholds where the room has none of its own."""
        thresholds = self._global_thresholds()
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                _room_schema(heating=CONF_THERMOSTAT in suggested.get(CONF_HEATING, {})), {**thresholds, **suggested}
            ),
            description_placeholders={key: f"{value:g}" for key, value in thresholds.items()},
            errors=errors,
        )

    def _global_thresholds(self) -> dict[str, float]:
        defaults = Thresholds()
        options = self._get_entry().options
        return {
            CONF_MIN_MARGIN: options.get(CONF_MIN_MARGIN, defaults.min_margin),
        }

    def _room_data(self, user_input: dict[str, Any]) -> dict[str, Any]:
        """Leave out thresholds equal to the global ones, so the room follows later global changes."""
        thresholds = self._global_thresholds()
        data = {key: value for key, value in user_input.items() if thresholds.get(key) != value}
        if data[CONF_GLAZING] != GLAZING_CUSTOM:
            data.pop(CONF_U_VALUE, None)
        if CONF_THERMOSTAT not in data[CONF_HEATING]:
            del data[CONF_HEATING]
        return data

    def _validate(self, user_input: dict[str, Any] | None, room: ConfigSubentry | None) -> dict[str, str]:
        """Check the U-value, and that only one room controls a thermostat."""
        if user_input is None:
            return {}
        if thermostat := user_input[CONF_HEATING].get(CONF_THERMOSTAT):
            for other in self._get_entry().subentries.values():
                if other is not room and other.data.get(CONF_HEATING, {}).get(CONF_THERMOSTAT) == thermostat:
                    return {"base": "thermostat_in_use"}
        return _validate_u_value(user_input, room.data.get(CONF_U_VALUE) if room else None)


def _validate_u_value(user_input: dict[str, Any], stored_u_value: float | None) -> dict[str, str]:
    """Check that the selection and the custom U-value belong together."""
    u_value = user_input.get(CONF_U_VALUE)
    if user_input[CONF_GLAZING] == GLAZING_CUSTOM:
        return {} if u_value is not None else {CONF_U_VALUE: "u_value_missing"}
    # A value left over from before is dropped, a newly entered one must not be ignored silently
    return {CONF_U_VALUE: "u_value_not_selected"} if u_value not in (None, stored_u_value) else {}
