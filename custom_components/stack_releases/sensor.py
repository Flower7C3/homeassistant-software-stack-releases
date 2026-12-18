"""Sensors: latest version per selected track."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_TRACKS, DOMAIN, TRACK_DEFINITIONS
from .coordinator import StackReleasesCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: StackReleasesCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    tracks: list[str] = list(entry.data.get(CONF_TRACKS, []))
    async_add_entities(
        [StackReleaseSensor(coordinator, entry, track_id) for track_id in tracks],
        update_before_add=True,
    )


class StackReleaseSensor(CoordinatorEntity, SensorEntity):
    """Latest stable version for one track."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:tag-outline"

    def __init__(
        self,
        coordinator: StackReleasesCoordinator,
        entry: ConfigEntry,
        track_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._track_id = track_id
        meta = TRACK_DEFINITIONS[track_id]
        self._attr_unique_id = f"{entry.entry_id}_{track_id}"
        self._attr_name = meta["label"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id, meta["group"])},
            name=meta["group"],
            manufacturer="Stack Releases",
            model=meta["category"].upper(),
            entry_type="service",
        )
        self._attr_entity_registry_enabled_default = True

    @property
    def suggested_object_id(self) -> str:
        return f"stack_{self._track_id}"

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> str | None:
        row = (self.coordinator.data or {}).get(self._track_id)
        if not row:
            return None
        return row.get("version")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        row = (self.coordinator.data or {}).get(self._track_id) or {}
        return {
            "release_date": row.get("release_date"),
            "release_date_display": row.get("release_date_display"),
            "info_url": row.get("info_url"),
            "track_id": self._track_id,
        }