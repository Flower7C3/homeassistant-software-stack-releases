"""EOL-aware versions for your web stack (PHP, Drupal, Node.js, MariaDB, Apache, Nginx)."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import SoftwareStackCoordinator
from .labels import async_ensure_stack_labels, async_sync_version_entity_labels

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [Platform.SENSOR]
_FRONTEND_KEY = "frontend_registered"


async def _async_register_frontend(hass: HomeAssistant) -> None:
    if hass.data.get(DOMAIN, {}).get(_FRONTEND_KEY):
        return
    from .frontend import JSModuleRegistration

    await JSModuleRegistration(hass).async_register()
    hass.data.setdefault(DOMAIN, {})[_FRONTEND_KEY] = True


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up component."""
    await _async_register_frontend(hass)
    async_ensure_stack_labels(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up from config entry."""
    hass.data.setdefault(DOMAIN, {})
    async_ensure_stack_labels(hass)
    session = async_get_clientsession(hass)
    coordinator = SoftwareStackCoordinator(hass, session, entry)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        raise ConfigEntryNotReady(str(err)) from err
    hass.data[DOMAIN][entry.entry_id] = {"coordinator": coordinator}

    @callback
    def _sync_labels() -> None:
        async_sync_version_entity_labels(hass, entry.entry_id, coordinator.data)

    coordinator.async_add_listener(_sync_labels)
    _sync_labels()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await async_unload_entry(hass, entry)
    await async_setup_entry(hass, entry)