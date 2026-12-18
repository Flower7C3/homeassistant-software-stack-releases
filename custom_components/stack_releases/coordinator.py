"""Coordinator polling version APIs."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import timedelta
from typing import Any

from aiohttp import ClientSession
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_TRACKS, DEFAULT_SCAN_INTERVAL, DOMAIN
from .fetchers import fetch_all_tracks

_LOGGER = logging.getLogger(__name__)


class StackReleasesCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Aggregates release info for configured tracks."""

    def __init__(
        self,
        hass: HomeAssistant,
        session: ClientSession,
        entry: ConfigEntry,
    ) -> None:
        self._session = session
        self._entry = entry
        interval = entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
        )

    @property
    def track_ids(self) -> set[str]:
        tracks = self._entry.data.get(CONF_TRACKS) or self._entry.options.get(
            CONF_TRACKS
        )
        return set(tracks or [])

    async def _async_update_data(self) -> dict[str, Any]:
        tracks = self.track_ids
        if not tracks:
            return {}
        try:
            raw = await fetch_all_tracks(self._session, tracks)
        except Exception as err:
            raise UpdateFailed(str(err)) from err
        return {tid: asdict(info) for tid, info in raw.items()}