"""Sensors: latest version and release date per selected track."""

from __future__ import annotations

import datetime as dt
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_TRACKS,
    DOMAIN,
    EVENT_VERSION_CHANGED,
    is_runtime_track,
    runtime_entity_prefixes,
    track_meta,
)
from .coordinator import SoftwareStackCoordinator
from .labels import async_sync_version_entity_labels


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SoftwareStackCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    tracks = set(entry.data.get(CONF_TRACKS, []))
    manager = _SensorManager(coordinator, entry, async_add_entities)
    await manager.async_setup(tracks)


def _row(coordinator: SoftwareStackCoordinator, track_id: str) -> dict[str, Any]:
    return (coordinator.data or {}).get(track_id) or {}


def _flag_attrs(row: dict[str, Any]) -> dict[str, Any]:
    if not row:
        return {}
    deprecated = bool(row.get("is_deprecated"))
    return {
        "is_latest": bool(row.get("is_latest")),
        "is_lts": bool(row.get("is_lts")),
        "lts_codename": row.get("lts_codename"),
        "is_deprecated": deprecated,
        "is_depreciated": deprecated,
        "is_end_of_life": bool(row.get("is_end_of_life")),
        "supported_until": row.get("supported_until"),
        "eol_until": row.get("eol_until"),
    }


class _SensorManager:
    def __init__(
        self,
        coordinator: SoftwareStackCoordinator,
        entry: ConfigEntry,
        async_add_entities: AddEntitiesCallback,
    ) -> None:
        self._coordinator = coordinator
        self._entry = entry
        self._async_add_entities = async_add_entities
        self._tracks_added: set[str] = set()

    async def async_setup(self, tracks: set[str]) -> None:
        self._sync_runtime_entities(tracks)
        if runtime_entity_prefixes(tracks):
            self._coordinator.async_add_listener(self._on_coordinator_update)

    @callback
    def _on_coordinator_update(self) -> None:
        self._sync_runtime_entities(set(self._entry.data.get(CONF_TRACKS, [])))

    @callback
    def _sync_runtime_entities(self, tracks: set[str]) -> None:
        prefixes = runtime_entity_prefixes(tracks)
        if not prefixes:
            return
        data = self._coordinator.data or {}

        new: list[SensorEntity] = []
        for track_id in sorted(tid for tid in data if tid.startswith(prefixes)):
            if not is_runtime_track(track_id) or track_id in self._tracks_added:
                continue
            new.extend(_make_pair(self._coordinator, self._entry, track_id))
            self._tracks_added.add(track_id)
        if new:
            self._async_add_entities(new, update_before_add=True)
            async_sync_version_entity_labels(
                self._coordinator.hass,
                self._entry.entry_id,
                self._coordinator.data,
            )


def _make_pair(
    coordinator: SoftwareStackCoordinator,
    entry: ConfigEntry,
    track_id: str,
) -> list[SensorEntity]:
    return [
        StackReleaseVersionSensor(coordinator, entry, track_id),
        StackReleaseDateSensor(coordinator, entry, track_id),
    ]


class _StackReleaseSensorBase(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: SoftwareStackCoordinator,
        entry: ConfigEntry,
        track_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._track_id = track_id
        meta = track_meta(track_id)
        self._meta = meta
        self._picture = meta.get("picture")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id, meta["group"])},
            name=meta["group"],
            manufacturer="Software stack",
            model=meta["category"].upper(),
            entry_type="service",
        )
        self._attr_entity_registry_enabled_default = True

    @property
    def entity_picture(self) -> str | None:
        return self._picture

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


class StackReleaseVersionSensor(_StackReleaseSensorBase):
    def __init__(
        self,
        coordinator: SoftwareStackCoordinator,
        entry: ConfigEntry,
        track_id: str,
    ) -> None:
        super().__init__(coordinator, entry, track_id)
        self._attr_unique_id = f"{entry.entry_id}_{track_id}_version"
        self._attr_name = self._meta["label"]
        self._attr_icon = self._meta["icon"]
        self._attr_suggested_object_id = f"stack_{track_id}"
        self._last_reported_version: str | None = None

    @callback
    def _handle_coordinator_update(self) -> None:
        new_version = _row(self.coordinator, self._track_id).get("version")
        old_version = self._last_reported_version
        if (
            old_version is not None
            and new_version
            and new_version != old_version
        ):
            row = _row(self.coordinator, self._track_id)
            self.hass.bus.async_fire(
                EVENT_VERSION_CHANGED,
                {
                    "entity_id": self.entity_id,
                    "track_id": self._track_id,
                    "old_version": old_version,
                    "new_version": new_version,
                    "release_date": row.get("release_date"),
                    "info_url": row.get("info_url"),
                },
            )
        if new_version is not None:
            self._last_reported_version = str(new_version)
        self.async_write_ha_state()

    @property
    def native_value(self) -> str | None:
        return _row(self.coordinator, self._track_id).get("version")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        row = _row(self.coordinator, self._track_id)
        return {
            "release_date": row.get("release_date"),
            "release_date_display": row.get("release_date_display"),
            "info_url": row.get("info_url"),
            "track_id": self._track_id,
            **_flag_attrs(row),
        }


class StackReleaseDateSensor(_StackReleaseSensorBase):
    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:calendar"

    def __init__(
        self,
        coordinator: SoftwareStackCoordinator,
        entry: ConfigEntry,
        track_id: str,
    ) -> None:
        super().__init__(coordinator, entry, track_id)
        self._attr_unique_id = f"{entry.entry_id}_{track_id}_released"
        self._attr_translation_key = "release_date"
        self._attr_has_entity_name = True
        self._attr_name = self._meta["label"]
        self._attr_suggested_object_id = f"stack_{track_id}_wydano"

    @property
    def entity_picture(self) -> str | None:
        return None

    @property
    def native_value(self) -> dt.date | None:
        raw = _row(self.coordinator, self._track_id).get("release_date")
        if not raw:
            return None
        try:
            return dt.date.fromisoformat(str(raw)[:10])
        except ValueError:
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        row = _row(self.coordinator, self._track_id)
        return {
            "version": row.get("version"),
            "release_date_display": row.get("release_date_display"),
            "info_url": row.get("info_url"),
            "track_id": self._track_id,
            **_flag_attrs(row),
        }