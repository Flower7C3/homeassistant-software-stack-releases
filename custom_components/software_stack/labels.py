"""Sync Home Assistant entity labels from release lifecycle flags."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

LABEL_PREFIX = "Stack: "

_LABEL_I18N: dict[str, dict[str, str]] = {
    "active": {"en": "active", "pl": "aktywna"},
    "latest": {"en": "latest", "pl": "najnowsza"},
    "lts": {"en": "LTS", "pl": "LTS"},
    "deprecated": {"en": "deprecated", "pl": "deprecated"},
    "eol": {"en": "EOL", "pl": "EOL"},
}

_LABEL_STYLE: dict[str, dict[str, str | None]] = {
    "active": {"color": "green", "icon": "mdi:check-circle-outline"},
    "latest": {"color": "blue", "icon": "mdi:star-circle-outline"},
    "lts": {"color": "teal", "icon": "mdi:shield-check-outline"},
    "deprecated": {"color": "orange", "icon": "mdi:alert-outline"},
    "eol": {"color": "red", "icon": "mdi:close-circle-outline"},
}


def _label_registry_name(hass: HomeAssistant, key: str) -> str:
    lang = (hass.config.language or "en").split("-")[0].lower()
    tail = _LABEL_I18N[key].get(lang, _LABEL_I18N[key]["en"])
    return f"{LABEL_PREFIX}{tail}"

_MANAGED_KEYS = frozenset(_LABEL_I18N)


@callback
def async_ensure_stack_labels(hass: HomeAssistant) -> dict[str, str]:
    """Create stack labels in HA registry; return key -> label_id."""
    cached = hass.data.get(DOMAIN, {}).get("stack_label_ids")
    if cached:
        return cached

    registry = lr.async_get(hass)
    mapping: dict[str, str] = {}
    for key in _LABEL_I18N:
        style = _LABEL_STYLE[key]
        name = _label_registry_name(hass, key)
        entry = registry.async_get_label_by_name(name) or registry.async_get_label_by_name(
            f"{LABEL_PREFIX}{key}"
        )
        if entry is None:
            try:
                entry = registry.async_create(
                    name,
                    color=style.get("color"),
                    icon=style.get("icon"),
                )
            except ValueError:
                entry = registry.async_get_label_by_name(name)
        if entry:
            mapping[key] = entry.label_id

    hass.data.setdefault(DOMAIN, {})["stack_label_ids"] = mapping
    return mapping


def _label_keys_for_row(row: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    if row.get("is_end_of_life"):
        keys.add("eol")
    elif row.get("is_deprecated") or row.get("is_depreciated"):
        keys.add("deprecated")
    else:
        keys.add("active")
    if row.get("is_latest"):
        keys.add("latest")
    if row.get("is_lts"):
        keys.add("lts")
    return keys


@callback
def async_sync_version_entity_labels(
    hass: HomeAssistant,
    entry_id: str,
    coordinator_data: dict[str, Any] | None,
) -> None:
    """Attach managed stack labels to version sensors (preserve user labels)."""
    label_map = hass.data.get(DOMAIN, {}).get("stack_label_ids")
    if not label_map or not coordinator_data:
        return

    registry = er.async_get(hass)
    managed_ids = {label_map[k] for k in _MANAGED_KEYS if k in label_map}

    for track_id, row in coordinator_data.items():
        unique_id = f"{entry_id}_{track_id}_version"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        if not entity_id:
            continue
        ent = registry.async_get(entity_id)
        if not ent:
            continue

        want_keys = _label_keys_for_row(row)
        want_ids = {label_map[k] for k in want_keys if k in label_map}
        keep_user = ent.labels - managed_ids
        new_labels = keep_user | want_ids
        if new_labels != ent.labels:
            registry.async_update_entity(entity_id, labels=new_labels)