"""Fetch latest versions from upstream release feeds."""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import replace
from datetime import datetime
from typing import Any, Awaitable, Callable

from aiohttp import ClientSession

from .const import (
    EOL_MINOR_PRODUCTS,
    TRACK_NODE,
    drupal_track_id,
    eol_minor_enabled,
    eol_minor_track_id,
    node_enabled,
    node_track_id,
)
from .lifecycle import (
    LifecycleCatalog,
    discover_product_minor_lines,
    enrich_release,
    fetch_lifecycle_catalog,
)
from .models import ReleaseInfo

_LOGGER = logging.getLogger(__name__)

_PHP_MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}
_DRUPAL_STABLE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_SEMVER_TRIPLET = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_NODE_INDEX = "https://nodejs.org/dist/index.json"
_PACKAGIST_DRUPAL_CORE = "https://repo.packagist.org/p2/drupal/core.json"
_NODE_VERSION = re.compile(r"^v(\d+)\.\d+\.\d+$")
_MARIADB_LATEST = "https://downloads.mariadb.org/rest-api/mariadb/{line}/latest/"
_NGINX_DOWNLOAD_INDEX = "https://nginx.org/download/"
_APACHE_CHANGES = "https://downloads.apache.org/httpd/CHANGES_{line}"
_APACHE_VERSION = re.compile(r"Changes with Apache (\d+\.\d+\.\d+)")


def _parse_php_date(raw: str) -> tuple[str, str]:
    parts = raw.strip().split()
    if len(parts) != 3:
        return raw, raw
    day_s, mon_s, year_s = parts
    try:
        iso = datetime(
            int(year_s), _PHP_MONTHS.get(mon_s, 1), int(day_s)
        ).date().isoformat()
        return iso, raw
    except ValueError:
        return raw, raw


def _semver_key(version: str) -> tuple[int, int, int]:
    m = _SEMVER_TRIPLET.match(version.removeprefix("v"))
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


async def fetch_php_branch(
    session: ClientSession, branch: str
) -> ReleaseInfo | None:
    url = f"https://www.php.net/releases/index.php?json&version={branch}&max=1"
    try:
        async with session.get(url, timeout=30) as resp:
            if resp.status == 404:
                return None
            resp.raise_for_status()
            data: dict[str, Any] = await resp.json(content_type=None)
    except Exception as err:
        _LOGGER.debug("PHP %s: %s", branch, err)
        return None
    if not data:
        return None
    version, meta = next(iter(data.items()))
    raw_date = str(meta.get("date") or "")
    iso, display = _parse_php_date(raw_date)
    slug = version.replace(".", "_")
    return ReleaseInfo(
        version=version,
        release_date=iso,
        release_date_display=display or iso,
        info_url=f"https://www.php.net/releases/{slug}.php",
    )


async def _packagist_drupal_releases(session: ClientSession) -> list[dict[str, Any]]:
    async with session.get(_PACKAGIST_DRUPAL_CORE, timeout=60) as resp:
        resp.raise_for_status()
        payload: dict[str, Any] = await resp.json(content_type=None)
    releases: list[dict[str, Any]] = payload.get("packages", {}).get("drupal/core", [])
    if not releases:
        raise ValueError("Brak danych Drupal na Packagist")
    return releases


async def fetch_drupal_minor_lines(
    session: ClientSession, lines: list[str]
) -> dict[str, ReleaseInfo]:
    if not lines:
        return {}
    releases = await _packagist_drupal_releases(session)
    wanted = set(lines)
    best: dict[str, tuple[tuple[int, int, int], dict[str, Any]]] = {}
    for row in releases:
        version = str(row.get("version", "")).removeprefix("v")
        m = _DRUPAL_STABLE.match(version)
        if not m:
            continue
        line = f"{int(m.group(1))}.{int(m.group(2))}"
        if line not in wanted:
            continue
        key = _semver_key(version)
        prev = best.get(line)
        if prev is None or key > prev[0]:
            best[line] = (key, row)

    out: dict[str, ReleaseInfo] = {}
    for line in lines:
        picked = best.get(line)
        if picked is None:
            _LOGGER.debug("Drupal %s: brak stabilnego wydania na Packagist", line)
            continue
        _key, row = picked
        version = str(row["version"]).removeprefix("v")
        iso = str(row.get("time") or "")[:10]
        out[drupal_track_id(line)] = ReleaseInfo(
            version=version,
            release_date=iso,
            release_date_display=iso,
            info_url=f"https://www.drupal.org/project/drupal/releases/{version}",
        )
    return out


async def fetch_mariadb_line(
    session: ClientSession, line: str
) -> ReleaseInfo | None:
    url = _MARIADB_LATEST.format(line=line)
    try:
        async with session.get(url, timeout=45) as resp:
            if resp.status == 404:
                return None
            resp.raise_for_status()
            data: dict[str, Any] = await resp.json(content_type=None)
    except Exception as err:
        _LOGGER.debug("MariaDB %s: %s", line, err)
        return None
    releases: dict[str, Any] = data.get("releases") or {}
    if not releases:
        return None
    version = max(releases.keys(), key=_semver_key)
    rel = releases[version]
    iso = str(rel.get("date_of_release") or "")[:10]
    return ReleaseInfo(
        version=version,
        release_date=iso,
        release_date_display=iso,
        info_url="https://mariadb.com/kb/en/release-notes/",
    )


async def fetch_apache_line(session: ClientSession, line: str) -> ReleaseInfo | None:
    url = _APACHE_CHANGES.format(line=line)
    try:
        async with session.get(url, timeout=45) as resp:
            if resp.status == 404:
                return None
            resp.raise_for_status()
            text = await resp.text()
    except Exception as err:
        _LOGGER.debug("Apache %s: %s", line, err)
        return None
    m = _APACHE_VERSION.search(text)
    if not m:
        return None
    version = m.group(1)
    return ReleaseInfo(
        version=version,
        release_date="",
        release_date_display="",
        info_url=f"https://downloads.apache.org/httpd/CHANGES_{line}",
    )


async def fetch_nginx_line(session: ClientSession, line: str) -> ReleaseInfo | None:
    pattern = re.compile(rf"nginx-{re.escape(line)}\.(\d+)\.tar\.gz")
    try:
        async with session.get(_NGINX_DOWNLOAD_INDEX, timeout=45) as resp:
            resp.raise_for_status()
            html = await resp.text()
    except Exception as err:
        _LOGGER.debug("Nginx %s: %s", line, err)
        return None
    patches = [int(m.group(1)) for m in pattern.finditer(html)]
    if not patches:
        return None
    patch = max(patches)
    version = f"{line}.{patch}"
    return ReleaseInfo(
        version=version,
        release_date="",
        release_date_display="",
        info_url="https://nginx.org/en/download.html",
    )


_EOL_LINE_FETCHERS: dict[str, Callable[[ClientSession, str], Awaitable[ReleaseInfo | None]]] = {
    "mariadb": fetch_mariadb_line,
    "apache": fetch_apache_line,
    "nginx": fetch_nginx_line,
}


async def _fetch_lines_parallel(
    session: ClientSession,
    prefix: str,
    lines: list[str],
    fetch_one: Callable[[ClientSession, str], Awaitable[ReleaseInfo | None]],
) -> dict[str, ReleaseInfo]:
    if not lines:
        return {}
    results = await asyncio.gather(
        *[fetch_one(session, line) for line in lines],
        return_exceptions=True,
    )
    out: dict[str, ReleaseInfo] = {}
    for line, item in zip(lines, results, strict=True):
        if isinstance(item, BaseException) or item is None:
            continue
        out[eol_minor_track_id(prefix, line)] = item
    return out


async def fetch_node_majors(session: ClientSession) -> dict[str, ReleaseInfo]:
    async with session.get(_NODE_INDEX, timeout=30) as resp:
        resp.raise_for_status()
        rows: list[dict[str, Any]] = await resp.json()

    stable_rows = [
        r
        for r in rows
        if str(r.get("version", "")).startswith("v")
        and "-" not in str(r.get("version", ""))
    ]
    if not stable_rows:
        raise ValueError("Brak stabilnych wydań Node.js")

    latest_global_major: int | None = None
    m0 = _NODE_VERSION.match(str(stable_rows[0].get("version", "")))
    if m0:
        latest_global_major = int(m0.group(1))

    out: dict[str, ReleaseInfo] = {}
    seen: set[int] = set()
    for row in stable_rows:
        ver_full = str(row.get("version", ""))
        m = _NODE_VERSION.match(ver_full)
        if not m:
            continue
        major = int(m.group(1))
        if major in seen:
            continue
        seen.add(major)
        ver = ver_full.removeprefix("v")
        iso = str(row.get("date", ""))[:10]
        lts = row.get("lts")
        is_lts = bool(lts)
        codename = lts if isinstance(lts, str) else None
        out[node_track_id(major)] = ReleaseInfo(
            version=ver,
            release_date=iso,
            release_date_display=iso,
            info_url=f"https://nodejs.org/en/blog/release/v{ver}",
            is_latest=latest_global_major is not None and major == latest_global_major,
            is_lts=is_lts,
            lts_codename=codename,
        )
    return out


async def _fetch_php_branches(
    session: ClientSession, branches: list[str]
) -> dict[str, ReleaseInfo]:
    return await _fetch_lines_parallel(session, "php", branches, fetch_php_branch)


def _minor_line_sort_key(track_id: str, prefix: str) -> tuple[int, ...]:
    body = track_id.removeprefix(prefix).replace("_", ".")
    return tuple(int(p) for p in body.split(".") if p.isdigit())


def _mark_latest_flags(result: dict[str, ReleaseInfo]) -> dict[str, ReleaseInfo]:
    out = {tid: replace(info, is_latest=False) for tid, info in result.items()}

    def _pick_latest(prefix: str) -> None:
        p = f"{prefix}_"
        ids = [tid for tid in out if tid.startswith(p)]
        if not ids:
            return
        active = [tid for tid in ids if not out[tid].is_end_of_life]
        pool = active if active else ids
        latest = max(pool, key=lambda t: _minor_line_sort_key(t, p))
        out[latest] = replace(out[latest], is_latest=True)

    for meta in EOL_MINOR_PRODUCTS.values():
        _pick_latest(meta["prefix"])
    return out


async def fetch_all_tracks(
    session: ClientSession, track_ids: set[str]
) -> dict[str, ReleaseInfo]:
    catalog: LifecycleCatalog | None = await fetch_lifecycle_catalog(
        session, track_ids
    )
    result: dict[str, ReleaseInfo] = {}

    for umbrella in eol_minor_enabled(track_ids):
        meta = EOL_MINOR_PRODUCTS[umbrella]
        eol_key = meta["eol_key"]
        prefix = meta["prefix"]
        lines = discover_product_minor_lines(catalog, eol_key)
        if not lines:
            raise ValueError(f"Brak linii {meta['label']} (endoflife.date)")
        if eol_key == "drupal":
            result.update(await fetch_drupal_minor_lines(session, lines))
        elif eol_key == "php":
            result.update(await _fetch_php_branches(session, lines))
        else:
            fetch_one = _EOL_LINE_FETCHERS.get(eol_key)
            if fetch_one is None:
                continue
            result.update(await _fetch_lines_parallel(session, prefix, lines, fetch_one))

    if node_enabled(track_ids):
        result.update(await fetch_node_majors(session))

    missing: set[str] = set()
    for umbrella in eol_minor_enabled(track_ids):
        prefix = f"{EOL_MINOR_PRODUCTS[umbrella]['prefix']}_"
        if not any(k.startswith(prefix) for k in result):
            missing.add(umbrella)
    if node_enabled(track_ids) and not any(k.startswith("node_") for k in result):
        missing.add(TRACK_NODE)
    if missing:
        raise ValueError(f"Nie udało się pobrać: {', '.join(sorted(missing))}")

    result = {
        tid: enrich_release(tid, info, catalog) for tid, info in result.items()
    }
    return _mark_latest_flags(result)