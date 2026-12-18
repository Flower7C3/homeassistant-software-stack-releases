"""Constants for software_stack."""

from __future__ import annotations

import re
DOMAIN = "software_stack"
EVENT_VERSION_CHANGED = f"{DOMAIN}_version_changed"
CONF_TRACKS = "tracks"
CONFIG_ENTRY_VERSION = 1
DEFAULT_SCAN_INTERVAL = 6 * 60 * 60  # 6 h

TRACK_PHP = "php"
TRACK_DRUPAL = "drupal"
TRACK_NODE = "nodejs"
TRACK_MARIADB = "mariadb"
TRACK_APACHE = "apache"
TRACK_NGINX = "nginx"

EOL_MINOR_LINE_RE = re.compile(r"^\d+\.\d+$")
_EOL_RUNTIME_RE = re.compile(
    r"^(php|drupal|mariadb|apache|nginx)_(\d+_\d+)$"
)
_NODE_TRACK = re.compile(r"^node_(\d+)$")

_ICON_PHP = "mdi:language-php"
_ICON_DRUPAL = "mdi:drupal"
_ICON_NODE = "mdi:nodejs"
_ICON_MARIADB = "mdi:database"
_ICON_APACHE = "mdi:web"
_ICON_NGINX = "mdi:server-network"

_PIC_PHP = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/php.webp"
_PIC_DRUPAL = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/drupal.webp"
_PIC_NODE = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/nodejs.webp"
_PIC_MARIADB = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/mariadb.webp"
_PIC_APACHE = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/apache.webp"
_PIC_NGINX = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/nginx.webp"

# Umbrella config keys → runtime entity prefix + endoflife.date catalog key
EOL_MINOR_PRODUCTS: dict[str, dict[str, str]] = {
    TRACK_PHP: {
        "label": "PHP",
        "prefix": "php",
        "eol_key": "php",
        "eol_api": "php.json",
        "group": "PHP",
        "category": "php",
        "icon": _ICON_PHP,
        "picture": _PIC_PHP,
    },
    TRACK_DRUPAL: {
        "label": "Drupal",
        "prefix": "drupal",
        "eol_key": "drupal",
        "eol_api": "drupal.json",
        "group": "Drupal",
        "category": "drupal",
        "icon": _ICON_DRUPAL,
        "picture": _PIC_DRUPAL,
    },
    TRACK_MARIADB: {
        "label": "MariaDB",
        "prefix": "mariadb",
        "eol_key": "mariadb",
        "eol_api": "mariadb.json",
        "group": "MariaDB",
        "category": "mariadb",
        "icon": _ICON_MARIADB,
        "picture": _PIC_MARIADB,
    },
    TRACK_APACHE: {
        "label": "Apache HTTP Server",
        "prefix": "apache",
        "eol_key": "apache",
        "eol_api": "apache-http-server.json",
        "group": "Apache",
        "category": "apache",
        "icon": _ICON_APACHE,
        "picture": _PIC_APACHE,
    },
    TRACK_NGINX: {
        "label": "Nginx",
        "prefix": "nginx",
        "eol_key": "nginx",
        "eol_api": "nginx.json",
        "group": "Nginx",
        "category": "nginx",
        "icon": _ICON_NGINX,
        "picture": _PIC_NGINX,
    },
}

UMBRELLA_TRACKS = frozenset(EOL_MINOR_PRODUCTS) | {TRACK_NODE}

TRACK_DEFINITIONS: dict[str, dict[str, str]] = {
    **{
        key: {
            "label": meta["label"],
            "category": meta["category"],
            "group": meta["group"],
            "icon": meta["icon"],
            "picture": meta["picture"],
        }
        for key, meta in EOL_MINOR_PRODUCTS.items()
    },
    TRACK_NODE: {
        "label": "Node.js",
        "category": "node",
        "group": "Node.js",
        "icon": _ICON_NODE,
        "picture": _PIC_NODE,
    },
}

DEFAULT_TRACKS = tuple(TRACK_DEFINITIONS.keys())


def eol_minor_enabled(tracks: set[str]) -> set[str]:
    return tracks & set(EOL_MINOR_PRODUCTS)


def node_enabled(tracks: set[str]) -> bool:
    return TRACK_NODE in tracks


def php_enabled(tracks: set[str]) -> bool:
    return TRACK_PHP in tracks


def drupal_enabled(tracks: set[str]) -> bool:
    return TRACK_DRUPAL in tracks


def mariadb_enabled(tracks: set[str]) -> bool:
    return TRACK_MARIADB in tracks


def apache_enabled(tracks: set[str]) -> bool:
    return TRACK_APACHE in tracks


def nginx_enabled(tracks: set[str]) -> bool:
    return TRACK_NGINX in tracks


def runtime_entity_prefixes(tracks: set[str]) -> tuple[str, ...]:
    prefixes: list[str] = []
    for key in EOL_MINOR_PRODUCTS:
        if key in tracks:
            prefixes.append(f"{EOL_MINOR_PRODUCTS[key]['prefix']}_")
    if node_enabled(tracks):
        prefixes.append("node_")
    return tuple(prefixes)


def eol_minor_track_id(prefix: str, minor_line: str) -> str:
    return f"{prefix}_{minor_line.replace('.', '_')}"


def php_track_id(branch: str) -> str:
    return eol_minor_track_id("php", branch)


def drupal_track_id(minor_line: str) -> str:
    return eol_minor_track_id("drupal", minor_line)


def mariadb_track_id(minor_line: str) -> str:
    return eol_minor_track_id("mariadb", minor_line)


def apache_track_id(minor_line: str) -> str:
    return eol_minor_track_id("apache", minor_line)


def nginx_track_id(minor_line: str) -> str:
    return eol_minor_track_id("nginx", minor_line)


def node_track_id(major: int | str) -> str:
    return f"node_{major}"


def is_runtime_track(track_id: str) -> bool:
    return bool(_EOL_RUNTIME_RE.match(track_id) or _NODE_TRACK.match(track_id))


def _meta_for_eol_runtime(track_id: str, prefix: str) -> dict[str, str]:
    umbrella = next(
        k for k, m in EOL_MINOR_PRODUCTS.items() if m["prefix"] == prefix
    )
    base = TRACK_DEFINITIONS[umbrella]
    line = track_id.split("_", 1)[1].replace("_", ".")
    return {
        "label": f"{base['group']} {line}",
        "category": base["category"],
        "group": base["group"],
        "icon": base["icon"],
        "picture": base["picture"],
    }


def track_meta(track_id: str) -> dict[str, str]:
    if track_id in TRACK_DEFINITIONS:
        return TRACK_DEFINITIONS[track_id]
    m = _EOL_RUNTIME_RE.match(track_id)
    if m:
        return _meta_for_eol_runtime(track_id, m.group(1))
    m = _NODE_TRACK.match(track_id)
    if m:
        return {
            "label": f"Node.js {m.group(1)}.x",
            "category": "node",
            "group": "Node.js",
            "icon": _ICON_NODE,
            "picture": _PIC_NODE,
        }
    raise KeyError(track_id)


def umbrella_label(umbrella: str) -> str:
    return TRACK_DEFINITIONS[umbrella]["label"]


URL_BASE = "/software_stack"
JS_CARD_FILENAME = "software-stack-cards.js"
JS_CARD_VERSION = "17"