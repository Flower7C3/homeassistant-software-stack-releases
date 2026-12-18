"""Support / EOL schedules from endoflife.date."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
from dataclasses import dataclass, replace
from typing import Any

from aiohttp import ClientSession

from .const import EOL_MINOR_PRODUCTS, eol_minor_enabled
from .models import ReleaseInfo

_LOGGER = logging.getLogger(__name__)
_EOL_API = "https://endoflife.date/api"


@dataclass(frozen=True, slots=True)
class _CycleDates:
    support_until: str | None
    eol_until: str | None


@dataclass(frozen=True, slots=True)
class LifecycleCatalog:
    products: dict[str, dict[str, _CycleDates]]
    node: dict[str, _CycleDates]

    def minor_cycles(self, eol_key: str) -> dict[str, _CycleDates]:
        return self.products.get(eol_key, {})


def _parse_iso(value: Any) -> dt.date | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value[:10])
    except ValueError:
        return None


def _flags(support_until: str | None, eol_until: str | None) -> tuple[bool, bool]:
    today = dt.date.today()
    eol_d = _parse_iso(eol_until)
    sup_d = _parse_iso(support_until)
    is_end_of_life = eol_d is not None and today > eol_d
    is_deprecated = is_end_of_life or (sup_d is not None and today > sup_d)
    return is_deprecated, is_end_of_life


def _index_cycles(rows: list[dict[str, Any]]) -> dict[str, _CycleDates]:
    out: dict[str, _CycleDates] = {}
    for row in rows:
        cycle = str(row.get("cycle", ""))
        if not cycle:
            continue
        out[cycle] = _CycleDates(
            support_until=str(row["support"])[:10] if row.get("support") else None,
            eol_until=str(row["eol"])[:10] if row.get("eol") else None,
        )
    return out


def _minor_sort_key(branch: str) -> tuple[int, ...]:
    return tuple(int(p) for p in branch.split(".") if p.isdigit())


def discover_minor_lines(cycles: dict[str, _CycleDates]) -> list[str]:
    """All X.Y release lines from endoflife.date (including past EOL)."""
    from .const import EOL_MINOR_LINE_RE

    branches = [c for c in cycles if EOL_MINOR_LINE_RE.match(c)]
    return sorted(branches, key=_minor_sort_key)


def discover_product_minor_lines(
    catalog: LifecycleCatalog | None, eol_key: str
) -> list[str]:
    if catalog is None:
        return []
    return discover_minor_lines(catalog.minor_cycles(eol_key))


def discover_php_branches(catalog: LifecycleCatalog | None) -> list[str]:
    return discover_product_minor_lines(catalog, "php")


def discover_drupal_minors(catalog: LifecycleCatalog | None) -> list[str]:
    return discover_product_minor_lines(catalog, "drupal")


async def fetch_lifecycle_catalog(
    session: ClientSession, track_ids: set[str]
) -> LifecycleCatalog | None:
    enabled = eol_minor_enabled(track_ids)
    fetches: list[tuple[str, str]] = []
    for umbrella in enabled:
        meta = EOL_MINOR_PRODUCTS[umbrella]
        fetches.append((meta["eol_key"], meta["eol_api"]))

    from .const import node_enabled

    if node_enabled(track_ids):
        fetches.append(("node", "nodejs.json"))

    if not fetches:
        return LifecycleCatalog(products={}, node={})

    try:
        results = await asyncio.gather(
            *[_fetch_product(session, path) for _key, path in fetches],
            return_exceptions=True,
        )
    except Exception as err:
        _LOGGER.warning("Nie udało się pobrać harmonogramu endoflife.date: %s", err)
        return None

    products: dict[str, dict[str, _CycleDates]] = {}
    node_cycles: dict[str, _CycleDates] = {}
    for (eol_key, _path), raw in zip(fetches, results, strict=True):
        if isinstance(raw, BaseException):
            _LOGGER.warning("endoflife.date %s: %s", eol_key, raw)
            continue
        indexed = _index_cycles(raw)
        if eol_key == "node":
            node_cycles = indexed
        else:
            products[eol_key] = indexed

    return LifecycleCatalog(products=products, node=node_cycles)


async def _fetch_product(session: ClientSession, path: str) -> list[dict[str, Any]]:
    async with session.get(f"{_EOL_API}/{path}", timeout=45) as resp:
        resp.raise_for_status()
        data = await resp.json(content_type=None)
    return data if isinstance(data, list) else []


def _eol_key_for_track(track_id: str) -> str | None:
    for meta in EOL_MINOR_PRODUCTS.values():
        if track_id.startswith(f"{meta['prefix']}_"):
            return meta["eol_key"]
    if track_id.startswith("node_"):
        return "node"
    return None


def enrich_release(
    track_id: str,
    info: ReleaseInfo,
    catalog: LifecycleCatalog | None,
) -> ReleaseInfo:
    if catalog is None:
        return info
    eol_key = _eol_key_for_track(track_id)
    if eol_key is None:
        return info

    cycle: _CycleDates | None = None
    if eol_key == "node":
        cycle = catalog.node.get(track_id.removeprefix("node_"))
    else:
        branch = track_id.split("_", 1)[1].replace("_", ".")
        cycle = catalog.minor_cycles(eol_key).get(branch)

    if cycle is None:
        return info
    is_deprecated, is_end_of_life = _flags(cycle.support_until, cycle.eol_until)
    return replace(
        info,
        supported_until=cycle.support_until,
        eol_until=cycle.eol_until,
        is_deprecated=is_deprecated,
        is_end_of_life=is_end_of_life,
    )