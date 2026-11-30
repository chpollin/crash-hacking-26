/**
 * The filter row: origin chips whose glyph is the key of the marks, place-role chips (the
 * publication place a layer of its own, off by default), the chip that shows the natural
 * history specimens, a provider select, and the place search. Everything visible, no
 * disclosure.
 */
import { fold, glyph, h, num, replaceKeepingFocus } from "./dom.js";
import { NATURKUNDE_SLUG, ORIGINS } from "./state.js";

const SEARCH_HITS = 8;

/**
 * @param {{model: any, state: any, onChange: () => void, onPickPlace: (id: string|null) => void}} options
 */
export function createFilterBar({ model, state, onChange, onPickPlace }) {
  const { places, meta, roles } = model;
  const placeTotals = new Map();
  for (const b of model.bins) placeTotals.set(b.place, (placeTotals.get(b.place) ?? 0) + b.n);

  const chip = (label, icon, onclick, title = null) => {
    const n = h("span", { class: "n" });
    const btn = h("button", { type: "button", class: "chip", "aria-pressed": "true", title, onclick }, icon, h("span", { text: label }), n);
    return { btn, n };
  };
  const toggle = (arr, i) => {
    // The last pressed chip cannot be released: no chip pressed would mean an empty map that
    // the address could not tell from the default.
    const counts = (v, j) => v && !(arr === state.origins && ORIGINS[j].chip === false);
    if (arr[i] && arr.filter(counts).length === 1) return;
    arr[i] = !arr[i];
    onChange();
  };
  const originChips = ORIGINS.map((o, i) => chip(o.label, glyph(o.glyph), () => toggle(state.origins, i), o.title ?? null));
  // An origin without a chip (institution, decided away) keeps its slot but no button.
  originChips.forEach((c, i) => (c.btn.hidden = ORIGINS[i].chip === false));
  // A role no record has stays away, except a layer that is off by default (it is announced by its chip).
  const metaRoles = Array.isArray(meta.roles) ? meta.roles : null;
  const roleChips = roles.map((r, i) => {
    const c = chip(r.label, null, () => toggle(state.roles, i), r.off ? "Eigene Ebene, anfangs ausgeblendet" : null);
    c.shown = model.hasRoles && (r.off || !metaRoles || (metaRoles[i] ?? 0) > 0);
    return c;
  });
  const hasSpecimens = Object.hasOwn(meta.providers ?? {}, NATURKUNDE_SLUG);
  const specimens = hasSpecimens
    ? chip("Naturkunde-Belege", null, () => {
        state.naturkunde = !state.naturkunde;
        if (!state.naturkunde && state.providers?.has(NATURKUNDE_SLUG)) {
          state.providers.delete(NATURKUNDE_SLUG);
          if (!state.providers.size) state.providers = null;
        }
        onChange();
      }, meta.providers[NATURKUNDE_SLUG].name)
    : null;

  // On a phone the role chips give way to one select (the first screen holds at most 15
  // controls); it offers the default, everything, and each role alone. Other combinations are
  // made with the chips on a wide screen and shown here as „Rollen: Auswahl“.
  const roleSelect = h("select", { id: "rolle", class: "select role-select" });
  const roleSelectLabel = h("label", { for: "rolle", class: "visually-hidden", text: "Rolle des Orts" });
  const shownRoles = roles.map((r, i) => i).filter((i) => roleChips[i].shown);
  roleSelect.addEventListener("change", () => {
    const v = roleSelect.value;
    if (v === "default") state.roles = state.roleDefault.slice();
    else if (v === "all") state.roles = roles.map(() => true);
    else if (v.startsWith("r")) state.roles = roles.map((_, i) => i === Number(v.slice(1)));
    onChange();
  });
  const select = h("select", { id: "bestand", class: "select" });
  const selectLabel = h("label", { for: "bestand", class: "visually-hidden", text: "Bestand" });
  select.addEventListener("change", () => {
    const v = select.value;
    if (v === "*") state.providers = null;
    else if (v !== "+") state.providers = new Set([v]);
    onChange();
  });
  const providers = Object.entries(meta.providers ?? {}).sort((a, b) => (b[1].records ?? 0) - (a[1].records ?? 0));

  const sep = () => h("span", { class: "sep", "aria-hidden": "true" });
  const element = h(
    "div",
    { class: "filters", role: "group", "aria-label": "Filter" },
    originChips.map((c) => c.btn),
    sep(),
    roleChips.filter((c) => c.shown).map((c) => h("span", { class: "role-chip" }, c.btn)),
    shownRoles.length ? [roleSelectLabel, roleSelect] : null,
    specimens ? [sep(), specimens.btn] : null,
    selectLabel,
    select,
  );

  const search = h("input", { type: "search", id: "ort-suche", autocomplete: "off", placeholder: "Ort suchen", "aria-label": "Ort suchen", "aria-controls": "ort-treffer" });
  const hits = h("ul", { class: "search-hits", id: "ort-treffer", hidden: true });
  const picked = h("button", { type: "button", class: "chip picked", hidden: true, title: "Ort entfernen", onclick: () => onPickPlace(null) });
  const searchElement = h("div", { class: "search" }, search, hits, picked);
  search.addEventListener("input", renderHits);
  search.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && search.value) {
      e.stopPropagation();
      search.value = "";
      renderHits();
    } else if (e.key === "ArrowDown") {
      hits.querySelector("button")?.focus();
      e.preventDefault();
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
                    onPickPlace(id);
                    picked.focus();
                  },
                },
                h("span", { text: p.name }),
                h("span", { class: "num", text: num(placeTotals.get(id) ?? 0) }),
              ),
            ),
          )
        : [h("li", { class: "more", text: "Kein Ort gefunden." })],
    );
  }

  return {
    element,
    searchElement,
    /** Fill the dynamic parts from a computed view. */
    update(v) {
      const mark = (c, on, n, approx) => {
        c.btn.setAttribute("aria-pressed", String(on));
        c.n.textContent = `${approx && n ? "~" : ""}${num(n)}`;
      };
      originChips.forEach((c, i) => mark(c, state.origins[i], v.originCounts[i], v.originApprox));
      roleChips.forEach((c, i) => mark(c, state.roles[i], v.roleCounts[i], v.roleApprox));
      const isDefault = state.roles.every((on, i) => on === state.roleDefault[i]);
      const isAll = state.roles.every(Boolean);
      const single = state.roles.filter(Boolean).length === 1 ? state.roles.indexOf(true) : -1;
      const ropts = [h("option", { value: "default", text: "Alle Rollen" })];
      if (roles.some((r) => r.off)) ropts.push(h("option", { value: "all", text: "Alle Rollen mit Erscheinungsort" }));
      for (const i of shownRoles) ropts.push(h("option", { value: `r${i}`, text: `nur ${roles[i].label} (${Math.round(v.roleCounts[i])})` }));
      const value = isDefault ? "default" : isAll ? "all" : single >= 0 && shownRoles.includes(single) ? `r${single}` : "mix";
      if (value === "mix") ropts.push(h("option", { value: "mix", text: "Rollen: Auswahl", disabled: true }));
      roleSelect.replaceChildren(...ropts);
      roleSelect.value = value;
      if (specimens) mark(specimens, state.naturkunde, meta.providers[NATURKUNDE_SLUG].records ?? 0, false);

      const options = [h("option", { value: "*", text: "Alle Bestände" })];
      if (state.providers && state.providers.size > 1) options.push(h("option", { value: "+", text: `${state.providers.size} Bestände` }));
      for (const [slug, p] of providers) if (state.naturkunde || slug !== NATURKUNDE_SLUG) options.push(h("option", { value: slug, text: p.name ?? slug }));
      select.replaceChildren(...options);
      select.value = !state.providers ? "*" : state.providers.size > 1 ? "+" : [...state.providers][0];

      picked.hidden = !state.place;
      picked.textContent = state.place ? `Ort: ${places[state.place]?.name ?? state.place} ×` : "";
      search.hidden = !!state.place;
    },
  };
}
