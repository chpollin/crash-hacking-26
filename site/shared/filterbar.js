/**
 * The filters (UI-01): the collapsible left sidebar "Filters" with every facet and its live
 * count (Place source, Collection, Time open; Place role and Natural history collapsed), the active
 * filters as removable chips above the map, and the place search in the header.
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
import { fold, glyph, h, icon, num, replaceKeepingFocus } from "./dom.js";
import { NATURKUNDE_SLUG, ORIGINS, PARTS, filterDefaults, originDefault } from "./state.js";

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
 * @param {{model: any, state: any, domain: [number, number], phone: MediaQueryList, set: (patch: any) => Promise<void>,
 *   onPickPlace: (id: string) => Promise<void>, onRemoved: (done: Promise<void>) => void}} options
 */
export function createFilterBar({ model, state, domain, phone, set, onPickPlace, onRemoved }) {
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
  const originOpts = originIdx.map((i) => option(ORIGINS[i].label, glyph(ORIGINS[i].glyph), (box) => flip("origins", i, box, (j) => ORIGINS[j].chip !== false), ORIGINS[i].title ?? null));

  const providers = Object.entries(meta.providers ?? {}).sort((a, b) => (b[1].records ?? 0) - (a[1].records ?? 0));
  const provOpts = new Map(
    providers.map(([slug, p]) => [
      slug,
      option(p.name ?? slug, null, (box) => {
        const chosen = new Set(state.providers ?? []);
        if (box.checked) chosen.add(slug);
        else chosen.delete(slug);
        set({ providers: chosen.size ? chosen : null });
      }),
    ]),
  );
  const provSearch = h("input", { type: "search", class: "facet-search", autocomplete: "off", placeholder: "Search collections", "aria-label": "Search collections" });
  const provList = h("div", { class: "opt-list", role: "group", "aria-label": "Collections" }, [...provOpts.values()].map((o) => o.label));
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
  const yearInput = (id, label) => {
    const el = h("input", { type: "number", id, min: lo, max: hi, step: 1, inputmode: "numeric", placeholder: String(id === "von" ? lo : hi) });
    return { el, wrap: h("label", { class: "year-field" }, label, el) };
  };
  const inFrom = yearInput("von", "From");
  const inTo = yearInput("bis", "To");
  const readYear = (el) => {
    const v = Number(el.value);
    return el.value === "" || !Number.isFinite(v) ? null : Math.min(hi, Math.max(lo, Math.round(v)));
  };
  for (const el of [inFrom.el, inTo.el])
    el.addEventListener("change", () => {
      let from = readYear(inFrom.el);
      let to = readYear(inTo.el);
      if (from !== null && to !== null && from > to) [from, to] = [to, from];
      set({ from: from !== null && from <= lo ? null : from, to: to !== null && to >= hi ? null : to });
    });

  const group = (key, title, body, open) =>
    h("details", { class: "facet", "data-group": key, open: open || null }, h("summary", {}, icon(key), h("span", { text: title })), body);
  const groups = [
    group("herkunft", "Place source", h("div", { class: "opt-list", role: "group", "aria-label": "Place source" }, originOpts.map((o) => o.label)), true),
    group("bestand", "Collection", [provSearch, provList], true),
    group("zeit", "Time", h("div", { class: "year-fields" }, inFrom.wrap, inTo.wrap), true),
    roleOpts.length ? group("rolle", "Place role", h("div", { class: "opt-list", role: "group", "aria-label": "Place role" }, roleOpts.map((o) => o.label)), false) : null,
    specimenOpt ? group("naturkunde", "Natural history", h("div", { class: "opt-list" }, specimenOpt.label), false) : null,
  ].filter(Boolean);
  // Place source takes the icon of its mark, so the rail shows the key it filters.
  groups[0].querySelector("summary .icon").replaceWith(glyph("auth", 16));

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
  const panel = h(
    "div",
    { class: "panel", id: "auswahl-panel" },
    h("div", { class: "panel-head" }, h("h2", { id: "auswahl-title", text: "Filters" }), closeBtn),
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
  const chips = h("div", { class: "active-filters", role: "group", "aria-label": "Active filters" });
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
    for (const i of originIdx)
      if (state.origins[i] !== odef[i]) list.push(chip(`o${i}`, signOf(state.origins[i]), ORIGINS[i].label, glyph(ORIGINS[i].glyph, 12), () => ({ origins: state.origins.map((v, j) => (j === i ? odef[i] : v)) }), odef[i] && ORIGINS[i].chip !== false ? UNPLACED_NOTE : ""));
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

  // Place search in the header: a field on a wide screen, behind the magnifier on a phone.
  const search = h("input", { type: "search", id: "ort-suche", autocomplete: "off", placeholder: "Search places", "aria-label": "Search places", "aria-controls": "ort-treffer" });
  const hits = h("ul", { class: "search-hits", id: "ort-treffer", hidden: true });
  const searchToggle = h("button", { type: "button", class: "icon-btn search-toggle", "aria-label": "Search places", "data-tip": "Search places", "aria-expanded": "false", "aria-controls": "ort-suche" }, icon("search"));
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
    } else if (e.key === "Enter") {
      // Enter in the field takes the first suggestion.
      hits.querySelector("button")?.click();
      e.preventDefault();
    }
  });
  // Up and Down move between the suggestions; Up from the first returns to the field.
  hits.addEventListener("keydown", (e) => {
    const all = [...hits.querySelectorAll("button")];
    const i = all.indexOf(document.activeElement);
    if (e.key === "Escape") {
      e.stopPropagation();
      search.focus();
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const next = i + (e.key === "ArrowDown" ? 1 : -1);
      if (next < 0) search.focus();
      else all[Math.min(next, all.length - 1)]?.focus();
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
                    // Focus goes to the place chip the pick creates, never to the body.
                    onPickPlace(id).then(() => chips.querySelector('[data-key="ort"]')?.focus());
                  },
                },
                h("span", { text: p.name }),
              ),
            ),
          )
        : [h("li", { class: "more", text: "No places found." })],
    );
  }

  setOpen(open, false);

  return {
    sidebar,
    chips,
    searchElement,
    headToggle,
    hiddenBy,
    /** Fill counts, checks and chips from a computed view. */
    update(v) {
      originIdx.forEach((i, k) => originOpts[k].set(state.origins[i], v.originCounts[i], v.originApprox[i]));
      roleIdx.forEach((i, k) => roleOpts[k].set(state.roles[i], v.roleCounts[i], v.roleApprox[i]));
      for (const [slug, o] of provOpts) {
        o.set(!!state.providers?.has(slug), v.providerCounts[slug] ?? 0, !!v.providerApprox[slug]);
        o.label.hidden = provHidden(slug);
      }
      if (specimenOpt) specimenOpt.set(state.naturkunde, v.specimenCount);
      if (document.activeElement !== inFrom.el) inFrom.el.value = state.from === null ? "" : String(state.from);
      if (document.activeElement !== inTo.el) inTo.el.value = state.to === null ? "" : String(state.to);
      renderChips();
    },
  };
}
