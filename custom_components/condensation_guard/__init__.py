"""Condensation Guard: room climate with a focus on condensation at windows."""

import hashlib
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .heating import HeatingControl, async_restore_all, async_setup_heating

type CondensationGuardConfigEntry = ConfigEntry[dict[str, HeatingControl]]

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_FILE = Path(__file__).parent / "condensation-guard-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILE.name}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Offer the dashboard card in the card picker."""
    if "frontend" in hass.config.components:
        await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(CARD_FILE), True)])
        # The hash makes browsers load the card again after an update
        content = await hass.async_add_executor_job(CARD_FILE.read_bytes)
        add_extra_js_url(hass, f"{CARD_URL}?v={hashlib.sha256(content).hexdigest()[:8]}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CondensationGuardConfigEntry) -> bool:
    """Set up the integration from a config entry."""
    entry.runtime_data = await async_setup_heating(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Reload when options change or rooms are added, changed or removed
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded and entry.disabled_by:
        await async_restore_all(hass, entry)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Leave no raised setpoint and no file behind."""
    await (await async_restore_all(hass, entry)).async_remove()


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
