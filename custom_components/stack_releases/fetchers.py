"""Fetch latest versions from php.net, GitHub (Drupal), nodejs.org."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from aiohttp import ClientSession

from .const import (
    DRUPAL_MAJORS,
    NODE_MAJORS,
    PHP_BRANCHES,
    drupal_track_id,
    node_track_id,
    php_track_id,
)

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
_NODE_INDEX = "https://nodejs.org/dist/index.json"
_DRUPAL_TAGS = "https://api.github.com/repos/drupal/core/tags"


@dataclass(frozen=True, slots=True)
class ReleaseInfo:
    """Normalized release row for one track."""

    version: str
    release_date: str
    release_date_display: str
    info_url: str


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


async def fetch_php_branch(
    session: ClientSession, branch: str
) -> ReleaseInfo:
    url = f"https://www.php.net/releases/index.php?json&version={branch}&max=1"
    async with session.get(url, timeout=30) as resp:
        resp.raise_for_status()
        data: dict[str, Any] = await resp.json(content_type=None)
    if not data:
        raise ValueError(f"Brak danych PHP {branch}")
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


async def _drupal_tag_commit_date(
    session: ClientSession, tag_name: str
) -> str:
    ref_url = f"https://api.github.com/repos/drupal/core/git/refs/tags/{tag_name}"
    async with session.get(ref_url, timeout=30) as resp:
        resp.raise_for_status()
        ref = await resp.json()
    obj = ref["object"]
    if obj["type"] == "tag":
        async with session.get(obj["url"], timeout=30) as resp:
            resp.raise_for_status()
            tag_obj = await resp.json()
        sha = tag_obj["object"]["sha"]
    else:
        sha = obj["sha"]
    commit_url = f"https://api.github.com/repos/drupal/core/commits/{sha}"
    async with session.get(commit_url, timeout=30) as resp:
        resp.raise_for_status()
        commit = await resp.json()
    return str(commit["commit"]["committer"]["date"])[:10]


async def fetch_drupal_majors(session: ClientSession) -> dict[int, ReleaseInfo]:
    per_major: dict[int, tuple[tuple[int, int, int], str]] = {}
    page = 1
    while page <= 5:
        params = {"per_page": 100, "page": page}
        async with session.get(_DRUPAL_TAGS, params=params, timeout=30) as resp:
            resp.raise_for_status()
            tags: list[dict[str, str]] = await resp.json()
        if not tags:
            break
        for tag in tags:
            name = tag.get("name", "")
            m = _DRUPAL_STABLE.match(name)
            if not m:
                continue
            major, minor, patch = int(m[1]), int(m[2]), int(m[3])
            if major not in DRUPAL_MAJORS:
                continue
            key = (minor, patch)
            prev = per_major.get(major)
            if prev is None or key > prev[0]:
                per_major[major] = (key, name)
        if len(tags) < 100:
            break
        page += 1

    out: dict[int, ReleaseInfo] = {}
    for major, (_ver_key, tag_name) in per_major.items():
        iso = await _drupal_tag_commit_date(session, tag_name)
        out[major] = ReleaseInfo(
            version=tag_name,
            release_date=iso,
            release_date_display=iso,
            info_url=f"https://www.drupal.org/project/drupal/releases/{tag_name.replace('.', '-')}",
        )
    return out


async def fetch_node_index(session: ClientSession) -> dict[str, ReleaseInfo]:
    async with session.get(_NODE_INDEX, timeout=30) as resp:
        resp.raise_for_status()
        rows: list[dict[str, Any]] = await resp.json()

    def stable(row: dict[str, Any]) -> bool:
        ver = str(row.get("version", ""))
        return ver.startswith("v") and "-" not in ver

    stable_rows = [r for r in rows if stable(r)]
    out: dict[str, ReleaseInfo] = {}

    if stable_rows:
        row = stable_rows[0]
        ver = str(row["version"]).removeprefix("v")
        iso = str(row.get("date", ""))[:10]
        out[node_track_id("latest")] = ReleaseInfo(
            version=ver,
            release_date=iso,
            release_date_display=iso,
            info_url=f"https://nodejs.org/en/blog/release/v{ver}",
        )

    lts_row = next((r for r in stable_rows if r.get("lts")), None)
    if lts_row:
        ver = str(lts_row["version"]).removeprefix("v")
        iso = str(lts_row.get("date", ""))[:10]
        out[node_track_id("lts")] = ReleaseInfo(
            version=ver,
            release_date=iso,
            release_date_display=iso,
            info_url=f"https://nodejs.org/en/blog/release/v{ver}",
        )

    for major in NODE_MAJORS:
        prefix = f"v{major}."
        row = next(
            (r for r in stable_rows if str(r.get("version", "")).startswith(prefix)),
            None,
        )
        if not row:
            continue
        ver = str(row["version"]).removeprefix("v")
        iso = str(row.get("date", ""))[:10]
        out[node_track_id(str(major))] = ReleaseInfo(
            version=ver,
            release_date=iso,
            release_date_display=iso,
            info_url=f"https://nodejs.org/en/blog/release/v{ver}",
        )
    return out


async def fetch_all_tracks(
    session: ClientSession, track_ids: set[str]
) -> dict[str, ReleaseInfo]:
    """Fetch only requested tracks."""
    result: dict[str, ReleaseInfo] = {}
    need_drupal = any(t.startswith("drupal_") for t in track_ids)
    need_node = any(t.startswith("node_") for t in track_ids)

    for branch in PHP_BRANCHES:
        tid = php_track_id(branch)
        if tid in track_ids:
            result[tid] = await fetch_php_branch(session, branch)

    drupal_by_major: dict[int, ReleaseInfo] = {}
    if need_drupal:
        drupal_by_major = await fetch_drupal_majors(session)
        for major, info in drupal_by_major.items():
            tid = drupal_track_id(major)
            if tid in track_ids:
                result[tid] = info

    node_by_id: dict[str, ReleaseInfo] = {}
    if need_node:
        node_by_id = await fetch_node_index(session)
        for tid, info in node_by_id.items():
            if tid in track_ids:
                result[tid] = info

    missing = track_ids - result.keys()
    if missing:
        raise ValueError(f"Nie udało się pobrać: {', '.join(sorted(missing))}")
    return result