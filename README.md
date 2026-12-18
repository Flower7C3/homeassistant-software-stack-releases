# homeassistant-stack-releases

Integracja Home Assistant: najnowsze stabilne wersje PHP (8.1–8.6), Drupal (10–12) i Node.js (najnowsza, LTS, linie 18–26).

## Źródła

- PHP — [php.net releases JSON](https://www.php.net/releases/)
- Drupal — tagi [drupal/core](https://github.com/drupal/core) (GitHub API)
- Node.js — [nodejs.org/dist/index.json](https://nodejs.org/dist/index.json)

## Marketplace (HA 2026.11+)

**Przeglądanie / wyszukiwanie** (`Marketplace → Browse`) pokazuje tylko integracje z [katalogu HACS](https://github.com/hacs/default) — po merge PR tam (review trwa miesiące).

Do czasu wpisu w katalogu:

1. **Ustawienia → Marketplace → ⋮ → Własne repozytoria** (Custom repositories)
2. URL: `https://github.com/Flower7C3/homeassistant-stack-releases`, typ: **Integracja**
3. Odśwież Marketplace → **Pobierz** przy „Wersje oprogramowania”

Albo ręcznie: skopiuj `custom_components/stack_releases` do `config/custom_components/` i zrestartuj HA.

Konfiguracja: **Dodaj integrację → Wersje oprogramowania**.

## Dashboard

Plik `dashboards/stack_releases.yaml` — import w **Ustawienia → Panele → Dodaj dashboard → Importuj z YAML** (po dodaniu integracji). Encje mają prefiks `sensor.stack_*` (np. `sensor.stack_php_8_3`). Kolumna daty to atrybut `release_date`.

## Wdrożenie (t630)

Kod na serwerze: `opt/smarthome/homeassistant/config/custom_components/stack_releases/` — synchronizuj z tym repozytorium.