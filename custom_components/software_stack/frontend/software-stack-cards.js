/**
 * Lovelace: software-stack-hub (accordion) + software-stack-platform (single stack grid).
 */

const STACK_META = {
  php: {
    title: "PHP",
    icon: "mdi:language-php",
    prefix: "sensor.stack_php_",
    picture:
      "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/php.webp",
  },
  drupal: {
    title: "Drupal",
    icon: "mdi:drupal",
    prefix: "sensor.stack_drupal_",
    picture:
      "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/drupal.webp",
  },
  node: {
    title: "Node.js",
    icon: "mdi:nodejs",
    prefix: "sensor.stack_node_",
    picture:
      "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/nodejs.webp",
  },
  mariadb: {
    title: "MariaDB",
    icon: "mdi:database",
    prefix: "sensor.stack_mariadb_",
    picture:
      "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/mariadb.webp",
  },
  apache: {
    title: "Apache",
    icon: "mdi:web",
    prefix: "sensor.stack_apache_",
    picture:
      "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/apache.webp",
  },
  nginx: {
    title: "Nginx",
    icon: "mdi:server-network",
    prefix: "sensor.stack_nginx_",
    picture:
      "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/webp/nginx.webp",
  },
};

function fireEvent(node, type, detail) {
  node.dispatchEvent(
    new CustomEvent(type, { detail, bubbles: true, composed: true })
  );
}

const TRACK_ID_RE = {
  php: /^php_\d+_\d+$/,
  drupal: /^drupal_\d+_\d+$/,
  mariadb: /^mariadb_\d+_\d+$/,
  apache: /^apache_\d+_\d+$/,
  nginx: /^nginx_\d+_\d+$/,
  node: /^node_\d+$/,
};

function isVersionSensor(hass, entityId) {
  const st = hass.states[entityId];
  if (!st || st.attributes?.device_class === "date") return false;
  if (entityId.endsWith("_wydano")) return false;
  return true;
}

function trackSortNumbers(hass, entityId, stack) {
  const st = hass.states[entityId];
  const tid = st?.attributes?.track_id;
  if (tid) {
    const body = tid.replace(/^(php_|drupal_|mariadb_|apache_|nginx_|node_)/, "");
    const nums = body.split(/[_.]/).map((p) => parseInt(p, 10));
    if (nums.every((n) => !Number.isNaN(n))) return nums;
  }
  const slug = entityId.split(".")[1] || "";
  const patterns = {
    php: /stack_php_(\d+)_(\d+)/,
    drupal: /stack_drupal_(\d+)_(\d+)/,
    mariadb: /stack_mariadb_(\d+)_(\d+)/,
    apache: /stack_apache_(\d+)_(\d+)/,
    nginx: /stack_nginx_(\d+)_(\d+)/,
    node: /stack_node_(\d+)/,
  };
  const m = slug.match(patterns[stack]);
  if (m) return m.slice(1).map((p) => parseInt(p, 10));
  const ver = String(st?.state || "");
  const parts = ver.match(/\d+/g);
  if (parts) return parts.map((p) => parseInt(p, 10));
  return [0];
}

function compareTracksDesc(hass, a, b, stack) {
  const ka = trackSortNumbers(hass, a, stack);
  const kb = trackSortNumbers(hass, b, stack);
  const len = Math.max(ka.length, kb.length);
  for (let i = 0; i < len; i += 1) {
    const va = ka[i] ?? 0;
    const vb = kb[i] ?? 0;
    if (va !== vb) return vb - va;
  }
  return 0;
}

function versionEntities(hass, stack) {
  const trackRe = TRACK_ID_RE[stack];
  const prefix = STACK_META[stack]?.prefix;
  if (!trackRe && !prefix) return [];

  const ids = Object.keys(hass.states).filter((id) => {
    if (!id.startsWith("sensor.") || !isVersionSensor(hass, id)) return false;
    const tid = hass.states[id].attributes?.track_id;
    if (tid && trackRe?.test(tid)) return true;
    if (prefix && id.startsWith(prefix)) return true;
    return false;
  });

  return [...new Set(ids)].sort((a, b) => compareTracksDesc(hass, a, b, stack));
}

function dateEntityId(hass, versionId) {
  const tid = hass.states[versionId]?.attributes?.track_id;
  if (tid) {
    const match = Object.keys(hass.states).find((id) => {
      if (!id.startsWith("sensor.")) return false;
      const st = hass.states[id];
      return (
        st.attributes?.track_id === tid &&
        (st.attributes?.device_class === "date" || id.endsWith("_wydano"))
      );
    });
    if (match) return match;
  }
  const fallback = `${versionId}_wydano`;
  return hass.states[fallback] ? fallback : versionId.replace(/(\.[^.]+)$/, "$1_wydano");
}

function attrBool(attrs, key) {
  const v = attrs[key];
  return v === true || v === "true" || v === 1 || v === "1";
}

const STACK_LABEL_PREFIX = "Stack: ";

/** HA label_id → display fallback when hass.labels is empty in custom cards */
const STACK_LABEL_META = {
  stack_active: { key: "active", color: "green", icon: "mdi:check-circle-outline" },
  stack_latest: { key: "latest", color: "blue", icon: "mdi:star-circle-outline" },
  stack_lts: { key: "lts", color: "teal", icon: "mdi:shield-check-outline" },
  stack_deprecated: { key: "deprecated", color: "orange", icon: "mdi:alert-outline" },
  stack_eol: { key: "eol", color: "red", icon: "mdi:close-circle-outline" },
};

function stackLabelDisplay(hass, labelId) {
  const reg = hass?.labels?.[labelId];
  if (reg?.name) {
    return { name: reg.name, color: reg.color, icon: reg.icon };
  }
  const meta = STACK_LABEL_META[labelId];
  if (meta) {
    const tail = t(hass, `stack_label_${meta.key}`);
    return {
      name: `${STACK_LABEL_PREFIX}${tail}`,
      color: meta.color,
      icon: meta.icon,
    };
  }
  if (labelId.startsWith("stack_")) {
    const tail = labelId.replace(/^stack_/, "").replace(/_/g, " ");
    return { name: `${STACK_LABEL_PREFIX}${tail}` };
  }
  return { name: labelId };
}

function tileStatusClass(attrs) {
  if (attrBool(attrs, "is_end_of_life")) return "status-eol";
  if (attrBool(attrs, "is_deprecated") || attrBool(attrs, "is_depreciated"))
    return "status-deprecated";
  return "status-active";
}

function entityHaLabelIds(hass, entityId) {
  return hass?.entities?.[entityId]?.labels ?? [];
}

function managedStackLabelIds(hass) {
  /** @type {Record<string, string>} */
  const out = {};
  for (const [id, lbl] of Object.entries(hass?.labels || {})) {
    const name = lbl?.name;
    if (!name || !name.startsWith(STACK_LABEL_PREFIX)) continue;
    const key = name.slice(STACK_LABEL_PREFIX.length).toLowerCase();
    out[key] = id;
  }
  for (const [labelId, meta] of Object.entries(STACK_LABEL_META)) {
    if (!out[meta.key]) out[meta.key] = labelId;
  }
  return out;
}

function sectionHaLabelIds(hass, entityIds) {
  const ids = new Set();
  for (const eid of entityIds) {
    for (const lid of entityHaLabelIds(hass, eid)) ids.add(lid);
  }
  return [...ids].sort((a, b) =>
    stackLabelDisplay(hass, a).name.localeCompare(stackLabelDisplay(hass, b).name)
  );
}

function haLabelChipsHtml(hass, entityId) {
  const lids = entityHaLabelIds(hass, entityId);
  if (!lids.length) return "";
  return lids
    .map((lid) => {
      const { name, color, icon } = stackLabelDisplay(hass, lid);
      const colorCls = color ? ` color-${color}` : "";
      const iconHtml = icon
        ? `<ha-icon icon="${icon}" style="--mdc-icon-size:14px;margin-right:2px;"></ha-icon>`
        : "";
      return `<span class="ha-label-chip${colorCls}" title="${name}">${iconHtml}${name}</span>`;
    })
    .join("");
}

const ALL_STACKS = ["php", "drupal", "node", "mariadb", "apache", "nginx"];

const STACK_SELECT_OPTIONS = ALL_STACKS.map((id) => ({
  value: id,
  label: STACK_META[id]?.title || id,
}));

const STR = {
  en: {
    yes: "yes",
    no: "no",
    nd: "n/a",
    latest: "Latest",
    latest_short: "Latest",
    deprecated: "Deprecated",
    deprecated_short: "Dep.",
    legend_active: "Active",
    legend_latest: "Latest",
    legend_lts: "LTS",
    legend_deprecated: "Deprecated",
    legend_eol: "EOL",
    stack_label_active: "active",
    stack_label_latest: "latest",
    stack_label_lts: "LTS",
    stack_label_deprecated: "deprecated",
    stack_label_eol: "EOL",
    released: "Released",
    support_until: "Support until",
    no_entities: "No entities — enable stacks in integration options",
    visible_count: "Visible: {visible} / {total}",
    line_one: "{n} release line",
    line_many: "{n} release lines",
    empty_filter: "No tiles match the selected filters.",
    enable_stack:
      'Enable "{stack}" in Software stack versions integration options, then reload the integration. Entities: Settings → Devices & services → Entities → filter "stack_".',
    configure_stack: "Set platform (stack)",
    integration_title: "Software stack versions",
  },
  pl: {
    yes: "tak",
    no: "nie",
    nd: "n/d",
    latest: "Najnowsza",
    latest_short: "Najn.",
    deprecated: "Deprecated",
    deprecated_short: "Dep.",
    legend_active: "Aktywna",
    legend_latest: "Najnowsza",
    legend_lts: "LTS",
    legend_deprecated: "Deprecated",
    legend_eol: "EOL",
    stack_label_active: "aktywna",
    stack_label_latest: "najnowsza",
    stack_label_lts: "LTS",
    stack_label_deprecated: "deprecated",
    stack_label_eol: "EOL",
    released: "Wydanie",
    support_until: "Wsparcie do",
    no_entities:
      "Brak encji — włącz platformy w opcjach integracji",
    visible_count: "Widoczne: {visible} / {total}",
    line_one: "{n} linia",
    line_many: "{n} linii",
    empty_filter: "Brak kafli dla wybranego filtra.",
    enable_stack:
      'Włącz „{stack}” w opcjach integracji Wersje stacku, potem przeładuj integrację. Encje: Ustawienia → Urządzenia i usługi → Encje → filtr „stack_”.',
    configure_stack: "Ustaw platformę (stack)",
    integration_title: "Wersje stacku",
  },
};

function _lang(hass) {
  const raw = hass?.locale?.language || hass?.language || "en";
  return String(raw).toLowerCase().startsWith("pl") ? "pl" : "en";
}

function t(hass, key, vars) {
  const pack = STR[_lang(hass)] || STR.en;
  let s = pack[key] ?? STR.en[key] ?? key;
  if (vars) {
    Object.entries(vars).forEach(([k, v]) => {
      s = s.replaceAll(`{${k}}`, String(v));
    });
  }
  return s;
}

class SoftwareStackCardsBase extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._expanded = Object.fromEntries(
      ALL_STACKS.map((s, i) => [s, i === 0])
    );
    /** @type {Record<string, Set<string>>} */
    this._legendFilters = {};
  }

  setConfig(config) {
    this.config = config || {};
  }

  _expandedStorageKey() {
    const stacks = (this._stacks || ALL_STACKS).join(",");
    const key = this.config.storage_key || "hub";
    return `software-stack:expanded:${key}:${stacks}`;
  }

  _loadExpandedFromStorage() {
    try {
      const raw = localStorage.getItem(this._expandedStorageKey());
      return raw ? JSON.parse(raw) : null;
    } catch (_e) {
      return null;
    }
  }

  _saveExpandedToStorage() {
    if (this.config.remember_expanded === false) return;
    try {
      localStorage.setItem(
        this._expandedStorageKey(),
        JSON.stringify(this._expanded)
      );
    } catch (_e) {
      /* ignore quota */
    }
  }

  _applyExpandedState() {
    const stacks = this._stacks || ALL_STACKS;
    const next = Object.fromEntries(ALL_STACKS.map((s) => [s, false]));
    stacks.forEach((s) => {
      next[s] = false;
    });

    if (this.config.expand_all) {
      stacks.forEach((s) => {
        next[s] = true;
      });
    } else if (Array.isArray(this.config.expanded) && this.config.expanded.length) {
      this.config.expanded.forEach((s) => {
        if (stacks.includes(s)) next[s] = true;
      });
    } else if (this.config.stack) {
      next[this.config.stack] = true;
    } else {
      next.php = true;
    }

    if (this.config.remember_expanded !== false) {
      const saved = this._loadExpandedFromStorage();
      if (saved && typeof saved === "object") {
        stacks.forEach((s) => {
          if (typeof saved[s] === "boolean") next[s] = saved[s];
        });
      }
    }

    if (this.config.lock_sections) {
      stacks.forEach((s) => {
        next[s] = true;
      });
    }

    this._expanded = next;
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 4;
  }

  _moreInfo(entityId) {
    fireEvent(this, "hass-more-info", { entityId });
  }

  _openUrl(url) {
    if (url) window.open(url, "_blank", "noopener,noreferrer");
  }

  _toggle(stack) {
    if (this.config.lock_sections) return;
    this._expanded[stack] = !this._expanded[stack];
    this._saveExpandedToStorage();
    this._render();
  }

  _filterSetForStack(hass, stack) {
    const raw = this._legendFilters[stack];
    if (raw === null) return null;
    if (raw instanceof Set) return raw;
    const managed = managedStackLabelIds(hass);
    if (managed.active) return new Set([managed.active]);
    return null;
  }

  _matchesLegendFilter(hass, entityId, stack) {
    const selected = this._filterSetForStack(hass, stack);
    if (!selected?.size) return true;
    const lids = entityHaLabelIds(hass, entityId);
    const managed = managedStackLabelIds(hass);
    const defaultActiveOnly =
      selected.size === 1 && managed.active && selected.has(managed.active);
    if (!lids.length && defaultActiveOnly) {
      const attrs = hass.states[entityId]?.attributes || {};
      return (
        !attrBool(attrs, "is_end_of_life") &&
        !attrBool(attrs, "is_deprecated") &&
        !attrBool(attrs, "is_depreciated")
      );
    }
    if (!lids.length) return false;
    if (this.config?.filter_match === "all") {
      return [...selected].every((id) => lids.includes(id));
    }
    return [...selected].some((id) => lids.includes(id));
  }

  _toggleLegendFilter(stack, labelId) {
    const hass = this._hass;
    let set = this._legendFilters[stack];
    if (!(set instanceof Set)) {
      set = this._filterSetForStack(hass, stack) || new Set();
    }
    if (set.has(labelId)) set.delete(labelId);
    else set.add(labelId);
    if (set.size === 0) this._legendFilters[stack] = null;
    else this._legendFilters[stack] = new Set(set);
    this._render();
  }

  _legendBtnClass(hass, stack, labelId) {
    const f = this._filterSetForStack(hass, stack);
    if (!f?.size) return "";
    return f.has(labelId) ? "on" : "off";
  }

  _styles() {
    return `
      :host { display: block; }
      ha-card {
        padding: 0;
        overflow: hidden;
      }
      ha-card.column-layout .grid {
        grid-template-columns: 1fr;
      }
      ha-card.column-layout .ha-label-chip {
        font-size: 0.62rem;
        padding: 2px 5px;
      }
      .section-hdr {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 14px 16px;
        cursor: pointer;
        user-select: none;
        border-top: 1px solid var(--divider-color);
      }
      .section-hdr:first-child { border-top: none; }
      .section-hdr:hover { background: var(--secondary-background-color); }
      .section-hdr.locked {
        cursor: default;
      }
      .section-hdr.locked:hover {
        background: transparent;
      }
      .logo {
        width: 36px;
        height: 36px;
        border-radius: 8px;
        object-fit: contain;
        background: var(--secondary-background-color);
      }
      .hdr-text { flex: 1; min-width: 0; }
      .hdr-title {
        font-size: 1.05rem;
        font-weight: 600;
      }
      .hdr-sub {
        font-size: 0.8rem;
        opacity: 0.75;
      }
      .chevron {
        opacity: 0.6;
        transition: transform 0.2s;
      }
      .chevron.open { transform: rotate(180deg); }
      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(168px, 1fr));
        gap: 10px;
        padding: 0 12px 14px 12px;
      }
      .tile {
        border: 2px solid var(--divider-color);
        border-radius: 14px;
        padding: 10px 10px 12px 14px;
        cursor: pointer;
        background: var(--card-background-color, var(--primary-background-color));
        transition: box-shadow 0.15s, transform 0.12s;
        position: relative;
        overflow: hidden;
        min-height: 108px;
      }
      .tile::before {
        content: "";
        position: absolute;
        left: 0;
        top: 0;
        bottom: 0;
        width: 4px;
        border-radius: 14px 0 0 14px;
        background: var(--divider-color);
      }
      .tile.status-active {
        border-color: color-mix(in srgb, var(--success-color) 55%, var(--divider-color));
        background: color-mix(
          in srgb,
          var(--success-color) 7%,
          var(--card-background-color, var(--primary-background-color))
        );
        box-shadow: 0 1px 4px color-mix(in srgb, var(--success-color) 18%, transparent);
      }
      .tile.status-active::before {
        background: var(--success-color);
      }
      .tile.status-deprecated {
        border-color: color-mix(in srgb, var(--warning-color) 60%, var(--divider-color));
        background: color-mix(
          in srgb,
          var(--warning-color) 9%,
          var(--card-background-color, var(--primary-background-color))
        );
        box-shadow: 0 1px 4px color-mix(in srgb, var(--warning-color) 20%, transparent);
      }
      .tile.status-deprecated::before {
        background: var(--warning-color);
      }
      .tile.status-eol {
        border-color: color-mix(in srgb, var(--error-color) 65%, var(--divider-color));
        background: color-mix(
          in srgb,
          var(--error-color) 10%,
          var(--card-background-color, var(--primary-background-color))
        );
        box-shadow: 0 1px 5px color-mix(in srgb, var(--error-color) 22%, transparent);
        opacity: 0.92;
      }
      .tile.status-eol::before {
        background: var(--error-color);
      }
      .tile:hover {
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.14);
        transform: translateY(-1px);
      }
      .tile-body {
        position: relative;
        z-index: 0;
        padding-right: 2px;
      }
      .tile-name {
        font-size: 0.85rem;
        opacity: 0.85;
        margin-bottom: 4px;
        line-height: 1.25;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
      .tile-ver {
        font-size: 1.25rem;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
      }
      .tile-date {
        font-size: 0.78rem;
        opacity: 0.7;
        margin-top: 6px;
      }
      .tile-sup {
        font-size: 0.72rem;
        opacity: 0.65;
        margin-top: 4px;
      }
      .tile-labels {
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
        margin-top: 8px;
      }
      .ha-label-chip {
        display: inline-flex;
        align-items: center;
        font-size: 0.68rem;
        font-weight: 600;
        padding: 2px 8px;
        border-radius: 6px;
        line-height: 1.25;
        white-space: nowrap;
        background: var(--secondary-background-color);
        border: 1px solid var(--divider-color);
      }
      .ha-label-chip.color-green {
        border-color: color-mix(in srgb, var(--success-color) 55%, var(--divider-color));
        color: var(--success-color);
      }
      .ha-label-chip.color-blue {
        border-color: color-mix(in srgb, var(--primary-color) 55%, var(--divider-color));
        color: var(--primary-color);
      }
      .ha-label-chip.color-teal {
        border-color: color-mix(in srgb, var(--success-color) 45%, var(--divider-color));
      }
      .ha-label-chip.color-orange {
        border-color: color-mix(in srgb, var(--warning-color) 60%, var(--divider-color));
        color: var(--warning-color);
      }
      .ha-label-chip.color-red {
        border-color: color-mix(in srgb, var(--error-color) 60%, var(--divider-color));
        color: var(--error-color);
      }
      .empty {
        padding: 16px;
        opacity: 0.7;
        font-size: 0.9rem;
      }
      .legend {
        display: flex;
        flex-wrap: wrap;
        gap: 8px 10px;
        padding: 0 14px 10px 14px;
        font-size: 0.72rem;
        opacity: 0.92;
      }
      .legend .filter-btn {
        cursor: pointer;
        user-select: none;
        padding: 5px 10px;
        border-radius: 999px;
        border: 1px solid var(--divider-color);
        background: var(--secondary-background-color);
        transition: opacity 0.12s, border-color 0.12s, transform 0.1s;
      }
      .legend .filter-btn:hover {
        transform: translateY(-1px);
      }
      .legend .filter-btn::before {
        content: "";
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 6px;
        vertical-align: 0;
      }
      .legend .filter-btn.off {
        opacity: 0.45;
      }
      .legend .filter-btn.on {
        border-color: var(--primary-color);
        box-shadow: 0 0 0 1px color-mix(in srgb, var(--primary-color) 35%, transparent);
      }
      .legend .leg-color::before { background: var(--divider-color); }
      .legend .color-green::before { background: var(--success-color); }
      .legend .color-blue::before { background: var(--primary-color); }
      .legend .color-teal::before { background: var(--success-color); }
      .legend .color-orange::before { background: var(--warning-color); }
      .legend .color-red::before { background: var(--error-color); }
    `;
  }

  _renderSection(stack, forceOpen) {
    const meta = STACK_META[stack];
    const hass = this._hass;
    if (!meta || !hass) return "";

    const ids = versionEntities(hass, stack);
    const visibleIds = ids.filter((entityId) =>
      this._matchesLegendFilter(hass, entityId, stack)
    );
    const open = forceOpen || this._expanded[stack] || this.config.lock_sections;
    const locked = !!this.config.lock_sections;
    const filterSet = this._filterSetForStack(hass, stack);
    const filtering = !!filterSet?.size;
    const subtitle =
      ids.length === 0
        ? t(hass, "no_entities")
        : filtering
          ? t(hass, "visible_count", {
              visible: visibleIds.length,
              total: ids.length,
            })
          : t(hass, ids.length === 1 ? "line_one" : "line_many", { n: ids.length });

    const tiles = visibleIds
      .map((entityId) => {
        const st = hass.states[entityId];
        if (!st) return "";
        const attrs = st.attributes || {};
        const dateId = dateEntityId(hass, entityId);
        const dateSt = hass.states[dateId];
        const released =
          dateSt?.state && dateSt.state !== "unavailable"
            ? dateSt.state
            : attrs.release_date || "—";
        const sup = attrs.supported_until
          ? `${t(hass, "support_until")} ${attrs.supported_until}`
          : "";
        const labels = haLabelChipsHtml(hass, entityId);
        const status = tileStatusClass(attrs);
        return `
          <div class="tile ${status}" data-entity="${entityId}" data-url="${attrs.info_url || ""}">
            <div class="tile-body">
              <div class="tile-name">${st.attributes.friendly_name || entityId}</div>
              <div class="tile-ver">${st.state}</div>
              <div class="tile-date">${t(hass, "released")}: ${released}</div>
              ${labels ? `<div class="tile-labels">${labels}</div>` : ""}
              ${sup ? `<div class="tile-sup">${sup}</div>` : ""}
            </div>
          </div>`;
      })
      .join("");

    return `
      <div class="section-hdr${locked ? " locked" : ""}" data-stack="${stack}">
        <img class="logo" src="${meta.picture}" alt="" loading="lazy" />
        <div class="hdr-text">
          <div class="hdr-title">${meta.title}</div>
          <div class="hdr-sub">${subtitle}</div>
        </div>
        ${locked ? "" : `<ha-icon class="chevron ${open ? "open" : ""}" icon="mdi:chevron-down"></ha-icon>`}
      </div>
      ${
        open
          ? ids.length
            ? `<div class="legend">${sectionHaLabelIds(hass, ids)
                .map((labelId) => {
                  const { name, color } = stackLabelDisplay(hass, labelId);
                  const legCls = color ? `leg-color color-${color}` : "leg-color";
                  return `<span class="${legCls} filter-btn ${this._legendBtnClass(hass, stack, labelId)}" data-stack="${stack}" data-tag="${labelId}">${name}</span>`;
                })
                .join("")}</div>
              <div class="grid">${tiles || `<div class="empty">${t(hass, "empty_filter")}</div>`}</div>`
            : `<div class="empty">${t(hass, "enable_stack", { stack: meta.title })}</div>`
          : ""
      }
    `;
  }

  _bindRoot(root) {
    root.querySelectorAll(".filter-btn").forEach((el) => {
      el.onclick = (ev) => {
        ev.stopPropagation();
        this._toggleLegendFilter(el.dataset.stack, el.dataset.tag);
      };
    });
    root.querySelectorAll(".section-hdr").forEach((el) => {
      el.onclick = () => this._toggle(el.dataset.stack);
    });
    root.querySelectorAll(".tile").forEach((el) => {
      el.onclick = (ev) => {
        if (ev.detail === 2) {
          this._openUrl(el.dataset.url);
          return;
        }
        this._moreInfo(el.dataset.entity);
      };
    });
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    // platform card sets this._stacks in subclass
    const stacks = this._stacks || ALL_STACKS;
    const sections = stacks.map((s) => this._renderSection(s, !!this.config?.stack)).join("");
    const col = this.config?.column_layout ? " column-layout" : "";
    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <ha-card class="${col.trim()}">${sections}</ha-card>
    `;
    this._bindRoot(this.shadowRoot);
  }
}

class SoftwareStackHubCard extends SoftwareStackCardsBase {
  static getStubConfig() {
    return {
      type: "custom:software-stack-hub",
      expand_all: true,
      remember_expanded: true,
    };
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "stacks",
          required: false,
          selector: {
            select: {
              multiple: true,
              mode: "list",
              options: STACK_SELECT_OPTIONS,
            },
          },
        },
        {
          name: "expanded",
          required: false,
          selector: {
            select: {
              multiple: true,
              mode: "list",
              options: STACK_SELECT_OPTIONS,
            },
          },
        },
        { name: "expand_all", required: false, selector: { boolean: {} } },
        { name: "lock_sections", required: false, selector: { boolean: {} } },
        {
          name: "remember_expanded",
          required: false,
          selector: { boolean: {} },
        },
        { name: "storage_key", required: false, selector: { text: {} } },
        {
          name: "filter_match",
          required: false,
          selector: {
            select: {
              options: [
                { value: "any", label: "Filter: any selected tag" },
                { value: "all", label: "Filter: all selected tags" },
              ],
            },
          },
        },
      ],
    };
  }

  setConfig(config) {
    this.config = config || {};
    this._stacks = this.config.stacks?.length
      ? this.config.stacks
      : ALL_STACKS;
    this._applyExpandedState();
    this._render();
  }
}

class SoftwareStackPlatformCard extends SoftwareStackCardsBase {
  static getConfigForm() {
    return {
      schema: [
        {
          name: "stack",
          required: true,
          selector: {
            select: {
              options: STACK_SELECT_OPTIONS,
            },
          },
        },
      ],
    };
  }

  setConfig(config) {
    if (!config?.stack) throw new Error("Set platform (stack)");
    this.config = {
      lock_sections: true,
      expand_all: true,
      column_layout: false,
      ...config,
    };
    this._stacks = [config.stack];
    this._applyExpandedState();
    this._render();
  }
}

customElements.define("software-stack-hub", SoftwareStackHubCard);
customElements.define("software-stack-platform", SoftwareStackPlatformCard);

const DASHBOARD_I18N = {
  en: {
    title: "Software stack versions",
    view: "Overview",
    strategy_name: "Software stack versions",
    strategy_desc:
      "Columns per platform (PHP, Drupal, Node.js, MariaDB, Apache, Nginx) — always expanded.",
    none: "No integration",
    none_text:
      "Add **Software stack versions** under Settings → Devices & services, enable the platforms you need, then reload this dashboard.",
  },
  pl: {
    title: "Wersje stacku",
    view: "Przegląd",
    strategy_name: "Wersje stacku",
    strategy_desc:
      "Kolumny na platformę (PHP, Drupal, Node.js, MariaDB, Apache, Nginx) — zawsze rozwinięte.",
    none: "Brak integracji",
    none_text:
      "Dodaj **Wersje stacku** w Ustawienia → Urządzenia i usługi, włącz wybrane platformy i przeładuj panel.",
  },
};

function hasStackEntities(hass, stack) {
  const trackRe = TRACK_ID_RE[stack];
  const prefix = STACK_META[stack]?.prefix;
  if (!trackRe && !prefix) return false;
  return Object.keys(hass.states).some((id) => {
    if (!id.startsWith("sensor.") || !isVersionSensor(hass, id)) return false;
    const tid = hass.states[id].attributes?.track_id;
    if (tid && trackRe?.test(tid)) return true;
    return !!(prefix && id.startsWith(prefix));
  });
}

class SoftwareStackDashboardStrategy extends HTMLElement {
  static async generate(config, hass) {
    const lang = _lang(hass);
    const t = DASHBOARD_I18N[lang] || DASHBOARD_I18N.en;
    const stacks = (config?.stacks || []).length ? config.stacks : [...ALL_STACKS];
    const active = stacks.filter((s) => ALL_STACKS.includes(s));
    const cols = Math.max(1, Math.min(active.length || 3, 3));

    const anyData = active.some((s) => hasStackEntities(hass, s));
    if (!anyData && active.length) {
      return {
        title: t.title,
        views: [
          {
            title: t.none,
            path: "stack",
            icon: "mdi:tag-multiple-outline",
            type: "sections",
            max_columns: 1,
            sections: [
              {
                type: "grid",
                cards: [
                  {
                    type: "markdown",
                    content: `## ${t.none}\n\n${t.none_text}`,
                    grid_options: { columns: 12 },
                  },
                ],
              },
            ],
          },
        ],
      };
    }

    const sections = active.map((stack) => ({
      type: "grid",
      cards: [
        {
          type: "custom:software-stack-platform",
          stack,
          lock_sections: true,
          expand_all: true,
          column_layout: true,
          grid_options: { columns: 12 },
        },
      ],
    }));

    return {
      title: t.title,
      views: [
        {
          title: t.view,
          path: "stack",
          icon: "mdi:tag-multiple-outline",
          type: "sections",
          max_columns: cols,
          sections,
        },
      ],
    };
  }
}

customElements.define(
  "ll-strategy-dashboard-software-stack",
  SoftwareStackDashboardStrategy
);

const LEGACY_STRATEGY_TYPES = new Set(["stack-releases"]);
const LEGACY_CARD_TYPES = new Set([
  "stack-releases-hub",
  "stack-releases-platform",
]);
const OUR_STRATEGY_TYPE = "software-stack";
const OUR_CARD_TYPES = new Set(["software-stack-hub", "software-stack-platform"]);

function pruneLovelaceRegistries() {
  window.customStrategies = (window.customStrategies || []).filter(
    (s) =>
      !LEGACY_STRATEGY_TYPES.has(s.type) && s.type !== OUR_STRATEGY_TYPE
  );
  window.customCards = (window.customCards || []).filter(
    (c) => !LEGACY_CARD_TYPES.has(c.type) && !OUR_CARD_TYPES.has(c.type)
  );
}

pruneLovelaceRegistries();

window.customStrategies = window.customStrategies || [];
window.customStrategies.push({
  type: OUR_STRATEGY_TYPE,
  name: "Software stack versions",
  description:
    "Six stack columns (PHP, Drupal, Node.js, MariaDB, Apache, Nginx), always expanded.",
  documentationURL:
    "https://github.com/Flower7C3/homeassistant-software-stack-releases#dashboard",
  strategyType: "dashboard",
});

window.customCards = window.customCards || [];
window.customCards.push(
  {
    type: "software-stack-hub",
    name: "Software stack — overview",
    description: "All stack platforms — accordion with EOL-aware version tiles",
    preview: true,
    documentationURL:
      "https://github.com/Flower7C3/homeassistant-software-stack-releases",
  },
  {
    type: "software-stack-platform",
    name: "Software stack — one platform",
    description: "Single stack component (PHP, MariaDB, Nginx, …)",
    preview: true,
    documentationURL:
      "https://github.com/Flower7C3/homeassistant-software-stack-releases",
  }
);