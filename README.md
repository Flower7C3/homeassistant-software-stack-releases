# homeassistant-stack-releases

Integracja Home Assistant: wersje stacku WWW — PHP, Drupal, Node.js, MariaDB, Apache HTTP Server, Nginx (linie minor z harmonogramu EOL, także zakończone).

## Źródła

- PHP — [php.net releases JSON](https://www.php.net/releases/)
- Drupal — [Packagist drupal/core](https://packagist.org/packages/drupal/core)
- Node.js — [nodejs.org/dist/index.json](https://nodejs.org/dist/index.json)
- MariaDB — [downloads.mariadb.org REST](https://downloads.mariadb.org/rest-api/)
- Apache — [CHANGES_*](https://downloads.apache.org/httpd/)
- Nginx — [nginx.org/download](https://nginx.org/download/)
- Wsparcie / EOL — [endoflife.date](https://endoflife.date/) (`supported_until`, `eol_until`, `is_deprecated`)

## Marketplace (HA 2026.11+)

**Przeglądanie / wyszukiwanie** (`Marketplace → Browse`) pokazuje tylko integracje z [katalogu HACS](https://github.com/hacs/default) — po merge PR tam (review trwa miesiące).

Do czasu wpisu w katalogu:

1. **Ustawienia → Marketplace → ⋮ → Własne repozytoria** (Custom repositories)
2. URL: `https://github.com/Flower7C3/homeassistant-stack-releases`, typ: **Integracja**
3. Odśwież Marketplace → **Pobierz** przy „Wersje stacku”

Albo ręcznie: skopiuj `custom_components/software_stack` do `config/custom_components/` i zrestartuj HA.

Konfiguracja: **Dodaj integrację → Wersje stacku** (domena `software_stack`, v2.0). Stary wpis `stack_releases` usuń ręcznie — bez migracji. Encje `sensor.stack_*` zostają po ponownym dodaniu (te same `object_id`).

**Karty Lovelace:** `custom:software-stack-hub`, `custom:software-stack-platform`, strategia `custom:software-stack`.

## Dashboard

**Panel kolumnowy (jak Librus):** **Ustawienia → Panele → Dodaj panel** → *Wersje stacku* / *Software stack versions* — każda włączona platforma w osobnej kolumnie, sekcje zawsze rozwinięte. Import: `dashboards/software_stack_panel.yaml` (`strategy: custom:software-stack`).

Import `dashboards/software_stack.yaml` — klasyczny widok z akordeonem (**Ustawienia → Panele → Import YAML**).

- **`custom:software-stack-hub`** — sekcje per platforma (PHP, Drupal, Node.js, MariaDB, Apache, Nginx).
- **`custom:software-stack-platform`** — jedna platforma na pełny ekran (subview w YAML).

Lovelace w trybie **storage** rejestruje JS sam. Przy **YAML** dodaj zasób modułu z logów integracji po restarcie HA.

## Wdrożenie (t630)

Kod na serwerze: `opt/smarthome/homeassistant/config/custom_components/software_stack/` — synchronizuj z tym repozytorium.