/**
 * The filters (UI-01): the collapsible left sidebar "Auswahl" with every facet and its live
 * count (Herkunft, Bestand, Zeit open; Ortsrolle and Naturkunde-Belege collapsed), the active
 * filters as removable chips above the map, and the place search in the header.
 *
 * Collapsed, the sidebar is a narrow rail of icon buttons; on a phone it is a drawer over the
 * page. A count of zero greys its option and says so to screen readers. The open or collapsed
 * state of the sidebar is a per-viewer convenience in localStorage, not part of the address.
 */
import { fold, glyph, h, icon, num, replaceKeepingFocus } from "./dom.js";
import { NATURKUNDE_SLUG, ORIGINS, PARTS, originDefault, resetFilters } from "./state.js";

const SEARCH_HITS = 8;
const STORE_KEY = "kulturpool-cube-auswahl";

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
 * @param {{model: any, state: any, domain: [number, number], phone: MediaQueryList, onChange: () => void,
 *   onPickPlace: (id: string|null) => void, onRemoved: () => void}} options
 */
export function createFilterBar({ model, state, domain, phone, onChange, onPickPlace, onRemoved }) {
  const { places, meta, roles } = model;
  const [lo, hi] = domain;
  const placeTotals = new Map();
  for (const b of model.bins) placeTotals.set(b.place, (placeTotals.get(b.place) ?? 0) + b.n);

  /** One facet option: a labelled checkbox whose label holds the count. */
  const option = (name, mark, onToggle, tip = null) => {
    const box = h("input", { type: "checkbox" });
    const n = h("span", { class: "n" });
    const zero = h("span", { class: "visually-hidden" });
    const label = h("label", { class: "opt", "data-tip": tip }, box, mark, h("span", { class: "opt-name", text: name }), n, zero);
    box.addEventListener("change", () => onToggle(box));
    return {
      label,
      set(on, count, approx = false) {
        box.checked = on;
        n.textContent = `${approx && count ? "~" : ""}${num(count)}`;
        const none = Math.round(count) === 0;
        label.classList.toggle("is-zero", none);
        zero.textContent = none ? ", keine Treffer" : "";
      },
    };
  };
  // The last chosen origin or role cannot be released: none chosen would mean an empty map that
  // the address could not tell from the default.
  const flip = (arr, i, box, counts = () => true) => {
    if (arr[i] && arr.filter((v, j) => v && counts(j)).length === 1) {
      box.checked = true;
      return;
    }
    arr[i] = !arr[i];
    onChange();
  };

  const originIdx = ORIGINS.map((o, i) => i).filter((i) => ORIGINS[i].chip !== false);
  const originOpts = originIdx.map((i) => option(ORIGINS[i].label, glyph(ORIGINS[i].glyph), (box) => flip(state.origins, i, box, (j) => ORIGINS[j].chip !== false), ORIGINS[i].title ?? null));

  const providers = Object.entries(meta.providers ?? {}).sort((a, b) => (b[1].records ?? 0) - (a[1].records ?? 0));
  const provOpts = new Map(
    providers.map(([slug, p]) => [
      slug,
      option(p.name ?? slug, null, (box) => {
        const set = new Set(state.providers ?? []);
        if (box.checked) set.add(slug);
        else set.delete(slug);
        state.providers = set.size ? set : null;
        onChange();
      }),
    ]),
  );
  const provSearch = h("input", { type: "search", class: "facet-search", autocomplete: "off", placeholder: "Bestand suchen", "aria-label": "Bestand suchen" });
  const provList = h("div", { class: "opt-list", role: "group", "aria-label": "Bestände" }, [...provOpts.values()].map((o) => o.label));
  const provHidden = (slug) => {
    const q = fold(provSearch.value.trim());
    return (slug === NATURKUNDE_SLUG && !state.naturkunde) || (!!q && !fold(meta.providers[slug].name ?? slug).includes(q));
  };
  provSearch.addEventListener("input", () => {
    for (const [slug, o] of provOpts) o.label.hidden = provHidden(slug);
  });

  const metaRoles = Array.isArray(meta.roles) ? meta.roles : null;
  // A role no record has stays away, except a layer that is off by default.
  const roleIdx = roles.map((r, i) => i).filter((i) => model.hasRoles && (roles[i].off || !metaRoles || (metaRoles[i] ?? 0) > 0));
  const roleOpts = roleIdx.map((i) => option(roles[i].label, null, (box) => flip(state.roles, i, box), roles[i].off ? "Eigene Ebene, anfangs ausgeblendet" : null));

  const hasSpecimens = Object.hasOwn(meta.providers ?? {}, NATURKUNDE_SLUG);
  const specimenOpt = hasSpecimens
    ? option("Naturkunde-Belege zeigen", null, () => {
        state.naturkunde = !state.naturkunde;
        if (!state.naturkunde && state.providers?.has(NATURKUNDE_SLUG)) {
          state.providers.delete(NATURKUNDE_SLUG);
          if (!state.providers.size) state.providers = null;
        }
        onChange();
      }, meta.providers[NATURKUNDE_SLUG].name)
    : null;

  // Zeit: the range as text, synced both ways with the brush of the time band.
  const yearInput = (id, label) => {
    const el = h("input", { type: "number", id, min: lo, max: hi, step: 1, inputmode: "numeric", placeholder: String(id === "von" ? lo : hi) });
    return { el, wrap: h("label", { class: "year-field" }, label, el) };
  };
  const inFrom = yearInput("von", "von");
  const inTo = yearInput("bis", "bis");
  const readYear = (el) => {
    const v = Number(el.value);
    return el.value === "" || !Number.isFinite(v) ? null : Math.min(hi, Math.max(lo, Math.round(v)));
  };
  for (const el of [inFrom.el, inTo.el])
    el.addEventListener("change", () => {
      let from = readYear(inFrom.el);
      let to = readYear(inTo.el);
      if (from !== null && to !== null && from > to) [from, to] = [to, from];
      state.from = from !== null && from <= lo ? null : from;
      state.to = to !== null && to >= hi ? null : to;
      onChange();
    });

  const group = (key, title, body, open) =>
    h("details", { class: "facet", "data-group": key, open: open || null }, h("summary", {}, icon(key), h("span", { text: title })), body);
  const groups = [
    group("herkunft", "Herkunft des Orts", h("div", { class: "opt-list", role: "group", "aria-label": "Herkunft des Orts" }, originOpts.map((o) => o.label)), true),
    group("bestand", "Bestand", [provSearch, provList], true),
    group("zeit", "Zeit", h("div", { class: "year-fields" }, inFrom.wrap, inTo.wrap), true),
    roleOpts.length ? group("rolle", "Ortsrolle", h("div", { class: "opt-list", role: "group", "aria-label": "Ortsrolle" }, roleOpts.map((o) => o.label)), false) : null,
    specimenOpt ? group("naturkunde", "Naturkunde", h("div", { class: "opt-list" }, specimenOpt.label), false) : null,
  ].filter(Boolean);
  // Herkunft takes the icon of its mark, so the rail shows the key it filters.
  groups[0].querySelector("summary .icon").replaceWith(glyph("auth", 16));

  let open = phone.matches ? false : readOpen();
  const toggles = [];
  const toggle = (cls, labelOpen, labelClosed, name) => {
    const b = h("button", { type: "button", class: `icon-btn ${cls}`, "aria-controls": "auswahl-panel" }, icon(name));
    b.addEventListener("click", () => setOpen(!open, true));
    toggles.push({ b, labelOpen, labelClosed });
    return b;
  };
  const railToggle = toggle("rail-toggle", "Auswahl einklappen", "Auswahl öffnen", "sidebar");
  const headToggle = toggle("head-toggle", "Auswahl schließen", "Auswahl öffnen", "funnel");
  const closeBtn = h("button", { type: "button", class: "icon-btn panel-close", "aria-label": "Auswahl einklappen", "data-tip": "Auswahl einklappen" }, icon("close"));
  closeBtn.addEventListener("click", () => setOpen(false, true));
  // The rail: one button per group; it opens the sidebar with that group expanded.
  const railGroups = groups.map((g) => {
    const title = g.querySelector("summary span").textContent;
    const b = h("button", { type: "button", class: "icon-btn", "aria-label": `${title} öffnen`, "data-tip": title }, g.querySelector("summary svg").cloneNode(true));
    b.addEventListener("click", () => {
      g.open = true;
      setOpen(true, false);
      g.querySelector("summary").focus();
    });
    return b;
  });
  const rail = h("div", { class: "rail" }, railToggle, railGroups);
  const panel = h(
    "div",
    { class: "panel", id: "auswahl-panel" },
    h("div", { class: "panel-head" }, h("h2", { id: "auswahl-title", text: "Auswahl" }), closeBtn),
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

  // Active filters as removable chips; zurücksetzen removes them all.
  const chips = h("div", { class: "active-filters", role: "group", "aria-label": "Aktive Filter" });
  const chip = (key, text, mark, remove) =>
    h(
      "button",
      { type: "button", class: "chip", "data-key": key, "aria-label": `Filter entfernen: ${text}`, "data-tip": "Filter entfernen", onclick: () => (remove(), onChange(), onRemoved()) },
      mark,
      h("span", { text }),
      icon("close", 12),
    );
  function renderChips() {
    const list = [];
    const def = originDefault();
    for (const i of originIdx)
      if (state.origins[i] !== def[i]) list.push(chip(`o${i}`, state.origins[i] ? ORIGINS[i].label : `ohne ${ORIGINS[i].label}`, glyph(ORIGINS[i].glyph, 12), () => (state.origins[i] = def[i])));
    if (state.from !== null || state.to !== null) {
      const t = state.from !== null && state.to !== null ? `${state.from}–${state.to}` : state.from !== null ? `ab ${state.from}` : `bis ${state.to}`;
      list.push(chip("zeit", t, icon("zeit", 12), () => ((state.from = null), (state.to = null))));
    }
    for (const s of state.providers ?? []) list.push(chip(`p-${s}`, meta.providers[s]?.name ?? s, null, () => (state.providers.delete(s), state.providers.size || (state.providers = null))));
    if (!state.roles.every((v, i) => v === state.roleDefault[i]))
      list.push(chip("rolle", `Rolle: ${roles.filter((_, i) => state.roles[i]).map((r) => r.label).join(", ")}`, icon("rolle", 12), () => (state.roles = state.roleDefault.slice())));
    if (state.naturkunde) list.push(chip("natur", "Naturkunde-Belege", icon("naturkunde", 12), () => (state.naturkunde = false)));
    if (state.place) list.push(chip("ort", `Ort: ${places[state.place]?.name ?? state.place}`, icon("rolle", 12), () => onPickPlace(null)));
    if (state.teil) list.push(chip("teil", PARTS.find((p) => p.code === state.teil)?.label ?? state.teil, null, () => (state.teil = null)));
    // One chip removes itself; zurücksetzen appears once there are two to remove.
    if (list.length > 1) list.push(h("button", { type: "button", class: "text-btn", "data-key": "reset", text: "zurücksetzen", onclick: () => (resetFilters(state), onChange(), onRemoved()) }));
    chips.hidden = !list.length;
    replaceKeepingFocus(chips, list);
  }

  // Place search in the header: a field on a wide screen, behind the magnifier on a phone.
  const search = h("input", { type: "search", id: "ort-suche", autocomplete: "off", placeholder: "Ort suchen", "aria-label": "Ort suchen", "aria-controls": "ort-treffer" });
  const hits = h("ul", { class: "search-hits", id: "ort-treffer", hidden: true });
  const searchToggle = h("button", { type: "button", class: "icon-btn search-toggle", "aria-label": "Ort suchen", "data-tip": "Ort suchen", "aria-expanded": "false", "aria-controls": "ort-suche" }, icon("search"));
  const field = h("div", { class: "search-field" }, icon("search", 14), search, hits);
  const searchElement = h("div", { class: "search" }, searchToggle, field);
  const setSearchOpen = (on) => {
    searchElement.classList.toggle("is-open", on);
    searchToggle.setAttribute("aria-expanded", String(on));
    if (on) search.focus();
  };
  searchToggle.addEventListener("click", () => setSearchOpen(!searchElement.classList.contains("is-open")));
  search.addEventListener("input", renderHits);
  search.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      if (search.value) {
        search.value = "";
        renderHits();
      } else if (phone.matches) {
        setSearchOpen(false);
        searchToggle.focus();
      }
    } else if (e.key === "ArrowDown") {
      hits.querySelector("button")?.focus();
      e.preventDefault();
    }
  });
  hits.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      search.focus();
    }
  });

  function renderHits() {
    const q = fold(search.value.trim());
    hits.hidden = !q;
    if (!q) {
      hits.replaceChildren();
      return;
    }
    const found = Object.entries(places)
      .filter(([, p]) => fold(p.name).includes(q))
      .sort((a, b) => (placeTotals.get(b[0]) ?? 0) - (placeTotals.get(a[0]) ?? 0))
      .slice(0, SEARCH_HITS);
    replaceKeepingFocus(
      hits,
      found.length
        ? found.map(([id, p]) =>
            h(
              "li",
              {},
              h(
                "button",
                {
                  type: "button",
                  class: "list-btn",
                  "data-key": `hit-${id}`,
                  onclick: () => {
                    search.value = "";
                    renderHits();
                    if (phone.matches) setSearchOpen(false);
                    onPickPlace(id);
                    search.focus();
                  },
                },
                h("span", { text: p.name }),
              ),
            ),
          )
        : [h("li", { class: "more", text: "Kein Ort gefunden." })],
    );
  }

  setOpen(open, false);

  return {
    sidebar,
    chips,
    searchElement,
    headToggle,
    /** Fill counts, checks and chips from a computed view. */
    update(v) {
      originIdx.forEach((i, k) => originOpts[k].set(state.origins[i], v.originCounts[i], v.originApprox));
      roleIdx.forEach((i, k) => roleOpts[k].set(state.roles[i], v.roleCounts[i], v.roleApprox));
      for (const [slug, o] of provOpts) {
        o.set(!!state.providers?.has(slug), v.providerCounts?.[slug] ?? 0, v.providerApprox);
        o.label.hidden = provHidden(slug);
      }
      if (specimenOpt) specimenOpt.set(state.naturkunde, meta.providers[NATURKUNDE_SLUG].records ?? 0);
      if (document.activeElement !== inFrom.el) inFrom.el.value = state.from === null ? "" : String(state.from);
      if (document.activeElement !== inTo.el) inTo.el.value = state.to === null ? "" : String(state.to);
      renderChips();
    },
  };
}
