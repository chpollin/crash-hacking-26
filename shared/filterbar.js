/**
 * The filters (UI-01): the collapsible left sidebar "Filters" with every facet and its live
 * count and removable filters, and the place search in the header.
 *
 * Collapsed, the sidebar is a narrow rail of icon buttons; on a phone it is a drawer over the
 * page. A count of zero greys its option and says so to screen readers; an estimated count says
 * "about". A chip is relative to the defaults: "− Authority record" for a default option switched off,
 * "+ Place from text" for an option switched on that is off by default; removing it restores the
 * default. The open or collapsed state of the sidebar is a per-viewer convenience in
 * localStorage, not part of the address.
 *
 * Every change goes through `set(patch)` (the store), never by writing into the state.
 */
import { fold, h, icon, nRecords, num, replaceKeepingFocus } from "./dom.js";
import { NATURKUNDE_SLUG, OI, ORIGINS, PARTS, filterDefaults, originDefault } from "./state.js";
import { EARLY } from "./timescale.js";

const SEARCH_HITS = 8;
const COLLECTION_HITS = 6;
const STORE_KEY = "kulturpool-cube-auswahl";
const EDM_TYPES = ["IMAGE", "TEXT"];
const MISSING_TYPE = "No catalogue type term";
const ENGLISH_PLACE_NAMES = {
  "gnd-4066009-6": "Vienna",
};
const PLACE_KIND = { building: "Building", settlement: "Settlement", region: "Region", country: "Country" };

const stripAccents = (value) => value.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const searchKeys = (value) => [...new Set([fold(value), stripAccents(value)])];

function rank(keys, query) {
  if (keys.some((key) => query.includes(key))) return 0;
  if (keys.some((key) => query.some((q) => key.startsWith(q)))) return 1;
  if (keys.some((key) => query.some((q) => key.includes(q)))) return 2;
  return 3;
}

function autocomplete({ id, label, find, choose, onEscape, multiple = false }) {
  const list = h("ul", { id: `${id}-options`, class: "autocomplete-options", role: "listbox", "aria-label": label, "aria-multiselectable": multiple ? "true" : null, hidden: true });
  const status = h("p", { class: "autocomplete-status", role: "status", hidden: true });
  const input = h("input", {
    id, type: "text", role: "combobox", autocomplete: "off", spellcheck: "false",
    "aria-label": label, placeholder: label, "aria-autocomplete": "list",
    "aria-expanded": "false", "aria-controls": list.id,
  });
  const element = h("div", { class: "autocomplete" }, input, list, status);
  let items = [];
  let active = -1;
  let expanded = false;

  function activate(index, scroll = false) {
    active = index;
    if (index < 0) input.removeAttribute("aria-activedescendant");
    for (const [i, option] of [...list.children].entries()) {
      option.classList.toggle("is-active", i === index);
      if (!multiple) option.setAttribute("aria-selected", String(i === index));
      if (i === index) {
        input.setAttribute("aria-activedescendant", option.id);
        if (scroll) option.scrollIntoView({ block: "nearest" });
      }
    }
  }

  function close() {
    expanded = false;
    list.hidden = true;
    status.hidden = true;
    input.setAttribute("aria-expanded", "false");
    activate(-1);
  }

  function pick(item) {
    if (!item) return;
    choose(item);
    if (!multiple) return;
    render();
  }

  function render() {
    const previous = items[active]?.id;
    expanded = true;
    items = find(input.value.trim());
    const options = items.map((item, i) => h("li", {
      id: `${id}-option-${i}`, role: "option", "aria-selected": String(!!item.selected),
      onpointerdown: (e) => e.preventDefault(),
      onclick: () => pick(item),
    },
    h("span", { class: "autocomplete-main" },
      h("span", { text: item.name }),
      item.context ? h("span", { class: "autocomplete-context", text: item.context }) : null),
    item.count === null || item.count === undefined ? null
      : h("span", { class: "autocomplete-count", text: item.count, "aria-label": item.countLabel ?? null }),
    multiple ? h("span", { class: "autocomplete-check", "aria-hidden": "true", text: item.selected ? "✓" : "" }) : null));
    list.replaceChildren(...options);
    activate(items.findIndex((item) => item.id === previous));
    list.hidden = !items.length;
    status.hidden = !!items.length || !input.value.trim();
    status.textContent = status.hidden ? "" : "No matches.";
    input.setAttribute("aria-expanded", String(!!items.length));
  }

  input.addEventListener("input", (e) => {
    if (!e.isComposing) render();
  });
  input.addEventListener("compositionend", render);
  input.addEventListener("blur", close);
  input.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!expanded) render();
      if (!items.length) return;
      const next = e.key === "ArrowDown"
        ? Math.min(active + 1, items.length - 1)
        : active < 0 ? items.length - 1 : Math.max(active - 1, 0);
      activate(next, true);
    } else if (e.key === "Enter" && expanded && items.length) {
      e.preventDefault();
      pick(items[Math.max(0, active)]);
    } else if (e.key === "Escape" && (expanded || onEscape)) {
      e.preventDefault();
      e.stopPropagation();
      close();
      onEscape?.();
    }
  });
  return { element, input, close, refresh: () => { if (expanded) render(); } };
}

const readOpen = () => {
  try {
    return localStorage.getItem(STORE_KEY) !== "0";
  } catch {
    return true;
  }
};
const saveOpen = (open) => {
  try {
    localStorage.setItem(STORE_KEY, open ? "1" : "0");
  } catch {
    // Storage blocked (private window): the sidebar simply opens again next time.
  }
};

/**
 * @param {{model: any, state: any, domain: [number, number], phone: MediaQueryList, bandElement: HTMLElement, bandNavigation: HTMLElement, filterSummary: HTMLElement, set: (patch: any) => Promise<void>,
 *   onPickPlace: (id: string) => Promise<void>, onRemoved: (done: Promise<void>) => void,
 *   onObjectTypes: (retry?: boolean) => void}} options
 */
export function createFilterBar({ model, state, domain, phone, bandElement, bandNavigation, filterSummary, set, onPickPlace, onRemoved, onModelRecords, onObjectTypes }) {
  const { places, meta, roles } = model;
  const [lo, hi] = domain;
  const placeTotals = model.placeTotals();

  /** One facet option: a labelled checkbox whose label holds the count; its name says both. */
  const option = (name, mark, onToggle, tip = null) => {
    const box = h("input", { type: "checkbox" });
    const n = h("span", { class: "n", "aria-hidden": "true" });
    const label = h("label", { class: "opt", "data-tip": tip }, box, mark, h("span", { class: "opt-name", text: name }), n);
    box.addEventListener("change", () => onToggle(box));
    return {
      box,
      label,
      set(on, count, approx = false) {
        box.checked = on;
        const none = Math.round(count) === 0;
        n.textContent = `${approx && !none ? "about " : ""}${num(count)}`;
        label.classList.toggle("is-zero", none);
        box.setAttribute("aria-label", `${name}, ${none ? "no matches" : n.textContent}`);
      },
    };
  };
  // The last chosen origin or role cannot be released: none chosen would mean an empty map that
  // the address could not tell from the default.
  const flip = (key, i, box, counts = () => true) => {
    const arr = state[key];
    if (arr[i] && arr.filter((v, j) => v && counts(j)).length === 1) {
      box.checked = true;
      return;
    }
    set({ [key]: arr.map((v, j) => (j === i ? !v : v)) });
  };

  const originIdx = ORIGINS.map((o, i) => i).filter((i) => ORIGINS[i].chip !== false);
  // Keep both rule types together, independent of the export's column order.
  originIdx.sort((a, b) => Number(ORIGINS[a].key === "agent") - Number(ORIGINS[b].key === "agent"));
  const originOpts = originIdx.map((i) => {
    const source = ORIGINS[i];
    const row = option(source.label, null, (box) => flip("origins", i, box, (j) => ORIGINS[j].chip !== false));
    if (source.title) row.box.setAttribute("aria-description", source.title);
    return row;
  });
  const browseModels = h("button", { type: "button", class: "text-btn", hidden: true, text: "View model records", onclick: onModelRecords });
  const markReading = h("p", { class: "mark-reading", text: "Larger marks show more records." });
  const originOptions = h("div", { class: "opt-list", role: "group", "aria-label": "Place source" },
    originOpts.map((row) => row.label),
    browseModels,
    markReading,
  );

  const providers = Object.entries(meta.providers ?? {}).map(([id, p]) => {
    const name = p.name ?? id;
    return { id, name, keys: searchKeys(name) };
  });
  let counts = {};
  let estimates = {};
  const selectedCollections = h("span", { class: "collection-selected", hidden: true });
  const collectionSearch = autocomplete({
    id: "collection-search",
    label: "Search collections",
    multiple: true,
    find(value) {
      const query = searchKeys(value);
      return providers
        .filter(({ id }) => id !== NATURKUNDE_SLUG || state.naturkunde)
        .map((p) => ({ ...p, rank: rank(p.keys, query), selected: !!state.providers?.has(p.id) }))
        .filter((p) => p.rank < 3)
        .sort((a, b) => a.rank - b.rank || Number(b.selected) - Number(a.selected)
          || (counts[b.id] ?? 0) - (counts[a.id] ?? 0) || a.name.localeCompare(b.name))
        .slice(0, COLLECTION_HITS)
        .map((p) => ({ ...p, count: `${estimates[p.id] ? "About " : ""}${num(counts[p.id] ?? 0)}` }));
    },
    choose({ id }) {
      const chosen = new Set(state.providers ?? []);
      if (chosen.has(id)) chosen.delete(id);
      else chosen.add(id);
      set({ providers: chosen.size ? chosen : null });
    },
  });

  const hasObjectTypes = model.objectTypes().status !== "unavailable";
  const sameType = (kind, value) => state.objectType?.kind === kind && state.objectType.value === value;
  const pickType = (kind, value) => set({ objectType: sameType(kind, value) ? null : { kind, value } });
  const edmOptions = EDM_TYPES.map(value => option(value, null, () => pickType("edm", value)));
  const missingType = option(MISSING_TYPE, null, () => pickType("missing", null));
  const typeStatus = h("p", { class: "autocomplete-status", role: "status" });
  const typeRetry = h("button", { type: "button", class: "text-btn", hidden: true, text: "Retry", onclick: () => {
    typeGroup.querySelector("summary").focus();
    onObjectTypes(true);
  } });
  let sourceTypes = [];
  const sourceTypeKeys = new Map();
  const typeSearch = autocomplete({
    id: "object-type-search",
    label: "Search catalogue type terms",
    find(value) {
      const query = searchKeys(value);
      return sourceTypes.map(entry => ({ ...entry, rank: rank(entry.keys, query) }))
        .filter(entry => entry.rank < 3)
        .sort((a, b) => a.rank - b.rank || b.n - a.n || a.name.localeCompare(b.name, "en"))
        .slice(0, SEARCH_HITS)
        .map(entry => ({ ...entry, count: num(entry.n), countLabel: nRecords(entry.n) }));
    },
    choose({ id }) {
      typeSearch.close();
      typeSearch.input.value = "";
      if (!sameType("source", id)) pickType("source", id);
    },
  });
  const typeOptions = h("div", { class: "object-type-options", hidden: true },
    h("div", { class: "opt-list", role: "group", "aria-labelledby": "edm-type-label" },
      h("p", { id: "edm-type-label", class: "object-type-label", text: "Media type (EDM)" }),
      edmOptions.map(row => row.label),
    ),
    typeSearch.element,
    missingType.label,
  );

  function updateObjectTypes(facet) {
    if (!hasObjectTypes) return;
    const status = facet?.status;
    const ready = status === "ready";
    typeOptions.hidden = !ready;
    typeStatus.hidden = ready;
    typeRetry.hidden = status !== "error";
    const message = ready ? "" : status === "error" ? "Object types could not be loaded." : "Loading object types…";
    if (typeStatus.textContent !== message) typeStatus.textContent = message;
    if (!ready) return;
    EDM_TYPES.forEach((value, i) => {
      const count = facet.edm.find(entry => entry.value === value)?.n ?? 0;
      edmOptions[i].set(sameType("edm", value), count);
    });
    missingType.set(sameType("missing", null), facet.missing);
    sourceTypes = facet.source.map(({ value, n }) => {
      if (!sourceTypeKeys.has(value)) sourceTypeKeys.set(value, searchKeys(value));
      return { id: value, name: value, n, keys: sourceTypeKeys.get(value) };
    });
    typeSearch.refresh();
  }

  const metaRoles = Array.isArray(meta.roles) ? meta.roles : null;
  // A role no record has stays away, except a layer that is off by default.
  const roleIdx = roles.map((r, i) => i).filter((i) => model.hasRoles && (roles[i].off || !metaRoles || (metaRoles[i] ?? 0) > 0));
  const roleOpts = roleIdx.map((i) => option(roles[i].label, null, (box) => flip("roles", i, box), roles[i].off ? "Separate layer, hidden by default" : null));

  const hasSpecimens = Object.hasOwn(meta.providers ?? {}, NATURKUNDE_SLUG);
  const specimenPatch = (on) => {
    const p = { naturkunde: on };
    if (!on && state.providers?.has(NATURKUNDE_SLUG)) {
      const rest = new Set([...state.providers].filter((s) => s !== NATURKUNDE_SLUG));
      p.providers = rest.size ? rest : null;
    }
    return p;
  };
  const specimenOpt = hasSpecimens ? option("Show natural history specimens", null, () => set(specimenPatch(!state.naturkunde)), meta.providers[NATURKUNDE_SLUG].name) : null;

  // Time: the range as text, synced both ways with the brush of the time band.
  const yearInput = (id, label, placeholder, edge) => {
    const el = h("input", {
      type: "number", id, min: lo, max: hi, step: 1, inputmode: "numeric", placeholder,
      "data-tip": `${placeholder} year: ${edge}`,
    });
    return { el, wrap: h("label", { class: "year-field" }, label, el) };
  };
  const inFrom = yearInput("von", "From", "Earliest", lo);
  const inTo = yearInput("bis", "To", "Latest", hi);
  const earlierCheck = h("input", { type: "checkbox", onchange: () => set({ cubeAllYears: earlierCheck.checked }) });
  const earlierYears = h("label", { class: "opt", hidden: true }, earlierCheck, `Show years before ${EARLY}`);
  const readYear = (el) => {
    const v = Number(el.value);
    return el.value === "" || !Number.isFinite(v) ? null : Math.min(hi, Math.max(lo, Math.round(v)));
  };
  function applyYear(which, el) {
    if (el.validity.badInput) {
      el.value = state[which] ?? "";
      return;
    }
    const value = readYear(el);
    const next = value === null ? null : which === "from" ? Math.min(value, state.to ?? hi) : Math.max(value, state.from ?? lo);
    const year = next === (which === "from" ? lo : hi) ? null : next;
    el.value = year ?? "";
    set({ [which]: year });
  }
  for (const [which, el] of [["from", inFrom.el], ["to", inTo.el]]) {
    el.addEventListener("change", () => applyYear(which, el));
    el.addEventListener("keydown", (e) => {
      if (e.key !== "Enter") return;
      e.preventDefault();
      applyYear(which, el);
    });
  }

  const group = (key, title, body, open, summaryNote = null) =>
    h("details", { class: "facet", "data-group": key, open: open || null },
      h("summary", {}, icon(key), h("span", { text: title }), summaryNote, icon("chevron", 16)), body);
  const typeGroup = hasObjectTypes ? group("object-type", "Object type", [typeStatus, typeRetry, typeOptions], false) : null;
  if (typeGroup) {
    const summary = typeGroup.querySelector("summary");
    summary.dataset.tip = "Counts reflect the other active filters.";
    summary.setAttribute("aria-description", summary.dataset.tip);
  }
  const groups = [
    group("herkunft", "Place source", originOptions, true),
    group("zeit", "Time", [bandElement, h("div", { class: "year-fields" }, inFrom.wrap, inTo.wrap), earlierYears, bandNavigation], true),
    group("bestand", "Collection", collectionSearch.element, false, selectedCollections),
    typeGroup,
    roleOpts.length ? group("rolle", "Place role", h("div", { class: "opt-list", role: "group", "aria-label": "Place role" }, roleOpts.map((o) => o.label)), false) : null,
    specimenOpt ? group("naturkunde", "Natural history", h("div", { class: "opt-list" }, specimenOpt.label), false) : null,
  ].filter(Boolean);
  const collectionGroup = groups.find((g) => g.dataset.group === "bestand");
  collectionGroup.addEventListener("toggle", () => {
    if (!collectionGroup.open) collectionSearch.close();
  });
  typeGroup?.addEventListener("toggle", () => {
    if (typeGroup.open) onObjectTypes();
    else typeSearch.close();
  });

  let open = phone.matches ? false : readOpen();
  const toggles = [];
  const toggle = (cls, labelOpen, labelClosed, name) => {
    const b = h("button", { type: "button", class: `icon-btn ${cls}`, "aria-controls": "auswahl-panel" }, icon(name));
    b.addEventListener("click", () => setOpen(!open, true));
    toggles.push({ b, labelOpen, labelClosed });
    return b;
  };
  const railToggle = toggle("rail-toggle", "Collapse filters", "Open filters", "sidebar");
  const headToggle = toggle("head-toggle", "Close filters", "Open filters", "funnel");
  const closeBtn = h("button", { type: "button", class: "icon-btn panel-close", "aria-label": "Collapse filters", "data-tip": "Collapse filters" }, icon("close"));
  closeBtn.addEventListener("click", () => setOpen(false, true));
  // The rail: one button per group; it opens the sidebar with that group expanded.
  const railGroups = groups.map((g) => {
    const title = g.querySelector("summary span").textContent;
    const b = h("button", { type: "button", class: "icon-btn", "aria-label": `Open ${title} filters`, "data-tip": title }, g.querySelector("summary svg").cloneNode(true));
    b.addEventListener("click", () => {
      g.open = true;
      setOpen(true, false);
      g.querySelector("summary").focus();
    });
    return b;
  });
  const rail = h("div", { class: "rail" }, railToggle, railGroups);
  const chips = h("div", { class: "active-filters", role: "group", "aria-label": "Active filters" });
  const panel = h(
    "div",
    { class: "panel", id: "auswahl-panel" },
    h("div", { class: "panel-head" }, h("h2", { id: "auswahl-title", text: "Filters" }), closeBtn),
    filterSummary,
    chips,
    groups,
  );
  const sidebar = h("aside", { class: "auswahl", id: "auswahl", "aria-labelledby": "auswahl-title" }, rail, panel);

  /** Open or collapse; on a phone the open sidebar is a drawer and the rest of the page is inert. */
  function setOpen(next, focus) {
    open = next;
    if (!phone.matches) saveOpen(open);
    sidebar.classList.toggle("is-open", open);
    panel.hidden = !open;
    for (const t of toggles) {
      t.b.setAttribute("aria-expanded", String(open));
      t.b.setAttribute("aria-label", open ? t.labelOpen : t.labelClosed);
      t.b.dataset.tip = open ? t.labelOpen : t.labelClosed;
    }
    const drawer = phone.matches && open;
    for (const el of [document.querySelector(".site-head"), ...(sidebar.parentElement?.children ?? [])]) if (el && el !== sidebar) el.inert = drawer;
    if (!focus) return;
    if (open) panel.querySelector("summary")?.focus();
    else (phone.matches ? headToggle : railToggle).focus();
  }
  sidebar.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && open && phone.matches) {
      e.stopPropagation();
      setOpen(false, true);
    }
  });
  phone.addEventListener("change", () => setOpen(phone.matches ? false : readOpen(), false));

  // Active filters as removable chips, relative to the defaults; Reset removes them all.
  /** A chip: `sign` "+" (shown beyond the default), "−" (hidden against it) or null; `patch` undoes it. */
  const chip = (key, sign, text, mark, patch, note = "") => {
    const undo = (sign === "+" ? "Hide again" : sign === "−" ? "Show again" : "Remove filter") + note;
    const name = `${sign === "+" ? "with " : sign === "−" ? "without " : ""}${text}`;
    return h(
      "button",
      { type: "button", class: "chip", "data-key": key, "aria-label": `${name}: ${undo}`, "data-tip": undo, onclick: () => onRemoved(set(patch())) },
      sign ? h("span", { class: "chip-sign", "aria-hidden": "true", text: sign }) : null,
      mark,
      h("span", { text }),
      icon("close", 12),
    );
  };
  const signOf = (on) => (on ? "+" : "−");
  // Switching off a default-on origin or role narrows to placed records (model filterOf, placedOnly).
  const UNPLACED_NOTE = ". Also hides records without a place";
  // What the defaults hide, named on the reset button (decision of 2026-11-30: say it, keep the defaults).
  const odef = originDefault();
  const offByDefault = [...originIdx.filter((i) => !odef[i]).map((i) => ORIGINS[i].label), ...roleIdx.filter((i) => !state.roleDefault[i]).map((i) => roles[i].label), ...(hasSpecimens ? ["Natural history specimens"] : [])];
  const resetTip = `Restore defaults${offByDefault.length ? `. Hidden by default: ${offByDefault.join(", ")}` : ""}`;
  function renderChips() {
    const list = [];
    if (state.view === "wuerfel" && state.cubeAllYears) list.push(chip("early", null, `Before ${EARLY}`, icon("zeit", 12), () => ({ cubeAllYears: false })));
    for (const i of originIdx)
      if (state.origins[i] !== odef[i]) list.push(chip(`o${i}`, signOf(state.origins[i]), ORIGINS[i].label, null, () => ({ origins: state.origins.map((v, j) => (j === i ? odef[i] : v)) }), odef[i] && ORIGINS[i].chip !== false ? UNPLACED_NOTE : ""));
    for (const i of roleIdx)
      if (state.roles[i] !== state.roleDefault[i]) list.push(chip(`r${i}`, signOf(state.roles[i]), roles[i].label, icon("rolle", 12), () => ({ roles: state.roles.map((v, j) => (j === i ? state.roleDefault[i] : v)) }), state.roleDefault[i] ? UNPLACED_NOTE : ""));
    if (state.naturkunde) list.push(chip("natur", "+", "Natural history specimens", icon("naturkunde", 12), () => specimenPatch(false)));
    if (state.from !== null || state.to !== null) {
      const t = state.from !== null && state.to !== null ? `${state.from}–${state.to}` : state.from !== null ? `From ${state.from}` : `Through ${state.to}`;
      list.push(chip("zeit", null, t, icon("zeit", 12), () => ({ from: null, to: null })));
    }
    for (const s of state.providers ?? [])
      list.push(
        chip(`p-${s}`, null, meta.providers[s]?.name ?? s, null, () => {
          const rest = new Set([...state.providers].filter((x) => x !== s));
          return { providers: rest.size ? rest : null };
        }),
      );
    if (state.objectType) {
      const label = state.objectType.kind === "missing" ? MISSING_TYPE : state.objectType.value;
      list.push(chip("object-type", null, label, icon("object-type", 12), () => ({ objectType: null })));
    }
    if (state.place) list.push(chip("ort", null, `Place: ${places[state.place]?.name ?? state.place}`, icon("rolle", 12), () => ({ place: null })));
    if (state.teil) list.push(chip("teil", null, PARTS.find((p) => p.code === state.teil)?.label ?? state.teil, null, () => ({ teil: null })));
    // One chip removes itself; Reset appears once there are two to remove.
    if (list.length > 1) list.push(h("button", { type: "button", class: "text-btn", "data-key": "reset", "data-tip": resetTip, text: "Reset", onclick: () => onRemoved(set(filterDefaults(state))) }));
    chips.hidden = !list.length;
    replaceKeepingFocus(chips, list);
  }

  /**
   * What the selection hides, option by option, with the count each option would add under the
   * other filters (the tooltip of the total).
   * @returns {[string, number, boolean][]} label, count, estimate
   */
  function hiddenBy(v) {
    const out = [];
    for (const i of originIdx) if (!state.origins[i] && v.originCounts[i] >= 0.5) out.push([ORIGINS[i].label, v.originCounts[i], v.originApprox[i]]);
    for (const i of roleIdx) if (!state.roles[i] && v.roleCounts[i] >= 0.5) out.push([roles[i].label, v.roleCounts[i], v.roleApprox[i]]);
    if (hasSpecimens && !state.naturkunde && v.specimenCount >= 0.5) out.push(["Natural history specimens", v.specimenCount, false]);
    if (state.providers) {
      const rest = Object.entries(v.providerCounts).filter(([s]) => !state.providers.has(s));
      const n = rest.reduce((a, [, x]) => a + x, 0);
      if (n >= 0.5) out.push(["other collections", n, rest.some(([s]) => v.providerApprox[s])]);
    }
    if (v.filter.placedOnly && v.unplacedHidden >= 0.5) out.push(["no place", v.unplacedHidden, false]);
    return out;
  }

  const totalsWithDescendants = new Map(placeTotals);
  for (const [id, total] of placeTotals) {
    for (const parent of new Set(places[id]?.within ?? [])) {
      if (parent !== id) totalsWithDescendants.set(parent, (totalsWithDescendants.get(parent) ?? 0) + total);
    }
  }
  const placeIndex = Object.entries(places).map(([id, p]) => {
    const parentPlaces = (p.within ?? []).map((parent) => places[parent]).filter(Boolean);
    const parents = [...new Set(parentPlaces.map(parent => parent.name))]
      .filter((name) => name && name !== p.name);
    const aliases = Array.isArray(p.aliases) ? p.aliases.filter((s) => typeof s === "string") : [];
    const names = [p.name, ...aliases, ENGLISH_PLACE_NAMES[id]].filter(Boolean);
    return {
      id,
      name: p.name,
      context: parents.length > 2 ? [parents[0], parents.at(-1)].join(", ") : parents.join(", "),
      kind: PLACE_KIND[p.granularity],
      keys: names.flatMap(searchKeys),
      contextKeys: searchKeys([p.name, ...parents].join(" ")),
      total: totalsWithDescendants.get(id) ?? 0,
    };
  });
  const nameFrequency = new Map();
  for (const p of placeIndex) {
    const name = fold(p.name);
    nameFrequency.set(name, (nameFrequency.get(name) ?? 0) + 1);
  }
  const searchOverlay = h("div", { class: "place-search-overlay", id: "place-search-overlay", hidden: true });
  const searchToggle = h("button", {
    type: "button", class: "icon-btn search-toggle", "aria-label": "Search places", "data-tip": "Search places",
    "aria-expanded": "false", "aria-controls": searchOverlay.id,
  }, icon("search"));
  const searchElement = h("div", { class: "place-search" }, searchToggle, searchOverlay);
  const placeSearch = autocomplete({
    id: "place-search",
    label: "Search places",
    find(value) {
      if (!value) return [];
      const query = searchKeys(value.replace(/[,›]+\s*/g, " "));
      return placeIndex.map((p) => ({ ...p, rank: rank(p.keys, query) }))
        .filter((p) => p.rank < 3 || rank(p.contextKeys, query) < 3)
        .sort((a, b) => a.rank - b.rank || b.total - a.total || a.name.localeCompare(b.name) || a.id.localeCompare(b.id))
        .slice(0, SEARCH_HITS)
        .map((p) => ({
          ...p,
          context: [nameFrequency.get(fold(p.name)) > 1 ? p.kind : null, p.context].filter(Boolean).join(", "),
          count: p.total > 0 ? num(p.total) : null,
          countLabel: p.total > 0 ? `${num(p.total)} dated records at or within this place before filtering` : null,
        }));
    },
    choose({ id }) {
      closePlaceSearch(true);
      onPickPlace(id).then(() => (open ? chips.querySelector('[data-key="ort"]') : searchToggle)?.focus());
    },
    onEscape: () => closePlaceSearch(true),
  });
  searchOverlay.append(placeSearch.element);

  function closePlaceSearch(focus = false) {
    placeSearch.close();
    placeSearch.input.value = "";
    searchOverlay.hidden = true;
    searchToggle.setAttribute("aria-expanded", "false");
    if (focus) searchToggle.focus({ preventScroll: true });
  }
  searchToggle.addEventListener("click", () => {
    if (!searchOverlay.hidden) {
      closePlaceSearch(true);
      return;
    }
    searchOverlay.hidden = false;
    searchToggle.setAttribute("aria-expanded", "true");
    placeSearch.input.focus();
  });
  searchElement.addEventListener("focusout", (e) => {
    if (!searchOverlay.hidden && !searchElement.contains(e.relatedTarget)) closePlaceSearch();
  });
  document.addEventListener("pointerdown", (e) => {
    if (searchOverlay.hidden || searchElement.contains(e.target)) return;
    closePlaceSearch(document.activeElement === placeSearch.input);
  });

  setOpen(open, false);

  return {
    sidebar,
    chips,
    searchElement,
    headToggle,
    hiddenBy,
    closeOnPhone() {
      if (open && phone.matches) setOpen(false, false);
    },
    updateObjectTypes,
    /** Fill counts, checks and chips from a computed view. */
    update(v) {
      earlierYears.hidden = state.view !== "wuerfel" || model.first >= EARLY || model.last < EARLY;
      earlierCheck.checked = state.cubeAllYears || v.filter.axisFrom < EARLY;
      earlierCheck.disabled = !state.cubeAllYears && v.filter.axisFrom < EARLY;
      originIdx.forEach((i, k) => originOpts[k].set(state.origins[i], v.originCounts[i], v.originApprox[i]));
      browseModels.hidden = !meta.modelRecords || !state.origins[OI.agent] || state.modelList;
      markReading.hidden = state.view === "explore";
      roleIdx.forEach((i, k) => roleOpts[k].set(state.roles[i], v.roleCounts[i], v.roleApprox[i]));
      counts = v.providerCounts;
      estimates = v.providerApprox;
      collectionSearch.refresh();
      updateObjectTypes(v.objectTypes);
      const selected = state.providers?.size ?? 0;
      selectedCollections.hidden = !selected;
      selectedCollections.textContent = selected ? `${num(selected)} selected` : "";
      if (specimenOpt) specimenOpt.set(state.naturkunde, v.specimenCount);
      if (document.activeElement !== inFrom.el) inFrom.el.value = state.from === null ? "" : String(state.from);
      if (document.activeElement !== inTo.el) inTo.el.value = state.to === null ? "" : String(state.to);
      renderChips();
    },
  };
}
