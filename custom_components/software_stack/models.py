"""Shared data models."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReleaseInfo:
    """Normalized release row for one track."""

    version: str
    release_date: str
    release_date_display: str
    info_url: str
    is_latest: bool = False
    is_lts: bool = False
    lts_codename: str | None = None
    supported_until: str | None = None
    eol_until: str | None = None
    is_deprecated: bool = False
    is_end_of_life: bool = False