# Software stack versions (Home Assistant)

Home Assistant custom integration: Web stack release lines — PHP, Drupal, Node.js, MariaDB, Apache HTTP Server, and Nginx — with minor-line versions from upstream feeds and lifecycle data from [endoflife.date](https://endoflife.date/) (including ended-of-life lines).

## Data sources

| Track   | Source |
|--------|--------|
| PHP    | [php.net releases JSON](https://www.php.net/releases/) |
| Drupal | [Packagist `drupal/core`](https://packagist.org/packages/drupal/core) |
| Node.js | [nodejs.org `dist/index.json`](https://nodejs.org/dist/index.json) |
| MariaDB | [downloads.mariadb.org REST](https://downloads.mariadb.org/rest-api/) |
| Apache | [httpd `CHANGES_*`](https://downloads.apache.org/httpd/) |
| Nginx  | [nginx.org/download](https://nginx.org/download/) |
| Lifecycle | [endoflife.date](https://endoflife.date/) (`supported_until`, `eol_until`, `is_deprecated`) |

## Installation

### HACS (recommended)

Until the integration is listed in the [default HACS catalog](https://github.com/hacs/default):

1. **Settings → Marketplace → ⋮ → Custom repositories**
2. Repository: `https://github.com/Flower7C3/homeassistant-software-stack-releases`, category: **Integration**
3. Open **Marketplace**, find **Software stack versions**, and select **Download**

### Manual

1. Copy `custom_components/software_stack` into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

### Configure

1. **Settings → Devices & services → Add integration** → **Software stack versions** (domain: `software_stack`).
2. Enable the platforms you want in the config flow.

If you previously used `stack_releases`, remove that integration entry manually; there is no automatic migration. Re-adding `software_stack` keeps the same `sensor.stack_*` entity IDs.

## Lovelace

Custom cards (bundled with the integration):

- `custom:software-stack-hub` — accordion sections per platform
- `custom:software-stack-platform` — single platform, full view
- Strategy: `custom:software-stack` — column panel layout

Example dashboards are in `dashboards/software_stack.yaml` and `dashboards/software_stack_panel.yaml` (**Settings → Dashboards → Import**).

In **storage** mode, the integration registers the frontend module automatically. In **YAML** mode, add the module resource shown in the integration logs after restart.

## Version change notifications

**Settings → Automations → Create automation → Import blueprint** — **Software stack — nowa wersja**. Pick version sensors (`sensor.stack_*`, not `*_wydano`); optionally add a `notify.mobile_app_*` action.

Custom automations can listen for event `software_stack_version_changed` (`track_id`, `old_version`, `new_version`, `entity_id`).

## Column panel

**Settings → Dashboards → Add dashboard** can use the panel YAML, or import `dashboards/software_stack_panel.yaml` (`strategy: custom:software-stack`) for one column per enabled platform with sections expanded.