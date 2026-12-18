"""Config flow — multi-select PHP / Drupal / Node tracks."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_TRACKS,
    CONFIG_ENTRY_VERSION,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRACKS,
    DOMAIN,
    TRACK_DEFINITIONS,
)


def _tracks_selector(default: list[str] | None = None) -> selector.SelectSelector:
    options = [
        {"value": tid, "label": TRACK_DEFINITIONS[tid]["label"]}
        for tid in DEFAULT_TRACKS
    ]
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            multiple=True,
            mode=selector.SelectSelectorMode.LIST,
        )
    )


class StackReleasesConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle config flow."""

    VERSION = CONFIG_ENTRY_VERSION

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Create entry."""
        errors: dict[str, str] = {}
        if user_input is not None:
            tracks = user_input.get(CONF_TRACKS) or []
            if not tracks:
                errors["base"] = "no_tracks"
            else:
                await self.async_set_unique_id(DOMAIN)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Wersje oprogramowania",
                    data={CONF_TRACKS: tracks},
                    options={"scan_interval": DEFAULT_SCAN_INTERVAL},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_TRACKS, default=list(DEFAULT_TRACKS)): _tracks_selector(),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> StackReleasesOptionsFlow:
        return StackReleasesOptionsFlow(config_entry)


class StackReleasesOptionsFlow(config_entries.OptionsFlow):
    """Options: tracks + scan interval."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        entry = self._config_entry
        current_tracks = list(
            entry.options.get(CONF_TRACKS) or entry.data.get(CONF_TRACKS, [])
        )
        current_interval = int(
            entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL)
        )

        if user_input is not None:
            tracks = user_input.get(CONF_TRACKS) or []
            if not tracks:
                errors["base"] = "no_tracks"
            else:
                new_data = dict(entry.data)
                new_data[CONF_TRACKS] = tracks
                self.hass.config_entries.async_update_entry(
                    entry,
                    data=new_data,
                    options={
                        CONF_TRACKS: tracks,
                        "scan_interval": int(user_input["scan_interval"]),
                    },
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_create_entry(title="", data={})

        schema = vol.Schema(
            {
                vol.Required(CONF_TRACKS, default=current_tracks): _tracks_selector(
                    current_tracks
                ),
                vol.Required(
                    "scan_interval",
                    default=current_interval,
                ): vol.All(vol.Coerce(int), vol.Range(min=3600, max=86400)),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
        )