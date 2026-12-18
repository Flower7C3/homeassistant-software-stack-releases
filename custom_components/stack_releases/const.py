"""Constants for stack_releases."""

from __future__ import annotations

DOMAIN = "stack_releases"
CONF_TRACKS = "tracks"
CONFIG_ENTRY_VERSION = 1
DEFAULT_SCAN_INTERVAL = 6 * 60 * 60  # 6 h

PHP_BRANCHES = ("8.1", "8.2", "8.3", "8.4", "8.5", "8.6")
DRUPAL_MAJORS = (10, 11, 12)
NODE_MAJORS = (18, 20, 22, 24, 26)


def php_track_id(branch: str) -> str:
    return f"php_{branch.replace('.', '_')}"


def drupal_track_id(major: int) -> str:
    return f"drupal_{major}"


def node_track_id(kind: str) -> str:
    return f"node_{kind}"


TRACK_DEFINITIONS: dict[str, dict[str, str]] = {}
for _b in PHP_BRANCHES:
    tid = php_track_id(_b)
    TRACK_DEFINITIONS[tid] = {
        "label": f"PHP {_b}",
        "category": "php",
        "group": "PHP",
    }
for _m in DRUPAL_MAJORS:
    tid = drupal_track_id(_m)
    TRACK_DEFINITIONS[tid] = {
        "label": f"Drupal {_m}",
        "category": "drupal",
        "group": "Drupal",
    }
TRACK_DEFINITIONS[node_track_id("latest")] = {
    "label": "Node.js (najnowsza)",
    "category": "node",
    "group": "Node.js",
}
TRACK_DEFINITIONS[node_track_id("lts")] = {
    "label": "Node.js (LTS)",
    "category": "node",
    "group": "Node.js",
}
for _m in NODE_MAJORS:
    tid = node_track_id(str(_m))
    TRACK_DEFINITIONS[tid] = {
        "label": f"Node.js {_m}.x",
        "category": "node",
        "group": "Node.js",
    }

DEFAULT_TRACKS = tuple(TRACK_DEFINITIONS.keys())