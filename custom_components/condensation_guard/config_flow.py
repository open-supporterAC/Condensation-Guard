"""Config flow: outdoor sensors once, then one subentry per room."""

from collections.abc import Mapping
from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .calc import Thresholds
from .const import (
    CONF_GLAZING,
    CONF_HUMIDITY,
    CONF_MAX_HUMIDITY,
    CONF_MIN_DRYING,
    CONF_MIN_MARGIN,
    CONF_OUTDOOR_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_TEMPERATURE,
    CONF_U_VALUE,
    CONF_WINDOW,
    DEFAULT_GLAZING,
    DOMAIN,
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
            probatio.Required(CONF_MAX_HUMIDITY, default=defaults.max_humidity): _number(30, 90, 1, "%"),
            probatio.Required(CONF_MIN_DRYING, default=defaults.min_drying): _number(0, 5, 0.1, "g/m³"),
        }
    )


def _room_schema() -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(CONF_NAME): selector.TextSelector(),
            probatio.Required(CONF_TEMPERATURE): _sensor("temperature"),
            probatio.Required(CONF_HUMIDITY): _sensor("humidity"),
            probatio.Optional(CONF_WINDOW): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
            probatio.Required(CONF_GLAZING, default=DEFAULT_GLAZING): selector.SelectSelector(
                selector.SelectSelectorConfig(options=list(GLAZING_U_VALUES), translation_key=CONF_GLAZING)
            ),
            probatio.Optional(CONF_U_VALUE): _number(0.5, 6, 0.01, "W/(m²K)"),
            probatio.Optional(CONF_MIN_MARGIN): _number(0, 10, 0.1, "K"),
            probatio.Optional(CONF_MAX_HUMIDITY): _number(30, 90, 1, "%"),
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
        if user_input is not None:
            data = self._without_global_values(user_input)
            return self.async_create_entry(title=data.pop(CONF_NAME), data=data)
        return self._show_room_form("user", {})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Change an existing room."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            data = self._without_global_values(user_input)
            return self.async_update_and_abort(self._get_entry(), subentry, title=data.pop(CONF_NAME), data=data)
        return self._show_room_form("reconfigure", {**subentry.data, CONF_NAME: subentry.title})

    def _show_room_form(self, step_id: str, suggested: Mapping[str, Any]) -> SubentryFlowResult:
        """Show the form, with the global thresholds where the room has none of its own."""
        thresholds = self._global_thresholds()
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(_room_schema(), {**thresholds, **suggested}),
            description_placeholders={key: f"{value:g}" for key, value in thresholds.items()},
        )

    def _global_thresholds(self) -> dict[str, float]:
        defaults = Thresholds()
        options = self._get_entry().options
        return {
            CONF_MIN_MARGIN: options.get(CONF_MIN_MARGIN, defaults.min_margin),
            CONF_MAX_HUMIDITY: options.get(CONF_MAX_HUMIDITY, defaults.max_humidity),
        }

    def _without_global_values(self, user_input: dict[str, Any]) -> dict[str, Any]:
        """Leave out thresholds equal to the global ones, so the room follows later global changes."""
        thresholds = self._global_thresholds()
        return {key: value for key, value in user_input.items() if thresholds.get(key) != value}
