/**
 * The filter bar: count line, records without a place, the origin chips (they are the key of
 * the mark colours), place roles, the time band, place search, providers, and „Orte“, the
 * text equivalent of the figure, whose buttons open a mark exactly like a click on it.
 */
import { fold, h, num, replaceKeepingFocus, years } from "./dom.js";
import { ORIGINS, ROLES, anyFilter, resetFilters } from "./state.js";
import { createTimeBand, drawBars } from "./timeband.js";

/** Above this many marks the list names places instead of place-and-time marks. */
const LIST_PER_MARK_MAX = 300;
const LIST_SHOWN = 200;
const SEARCH_HITS = 8;

/**
 * @param {{model: any, state: any, onChange: () => void, onOpen: (g: any, opener: Element) => void,
 *   onZoomPlace: (id: string) => void}} options
 */
export function createFilterBar({ model, state, onChange, onOpen, onZoomPlace }) {
  const { places, meta } = model;
  const placeTotals = new Map();
  for (const b of model.bins) placeTotals.set(b.place, (placeTotals.get(b.place) ?? 0) + b.n);

  const countLine = h("p", { class: "count-line", "aria-live": "polite" });
  const countMode = h("p", { class: "count-mode" });
  const reset = h("button", {
    type: "button",
    class: "text-btn",
    text: "Filter zurücksetzen",
    onclick: () => {
      resetFilters(state);
      onChange();
    },
  });
  const countGroup = h("div", { class: "group" }, countLine, countMode, reset);

  const unplacedList = h("ul", { class: "unplaced-list" });
  const strip = h("canvas", { class: "strip", "aria-hidden": "true" });
  const unplacedGroup = h("section", { class: "group", "aria-labelledby": "h-unplaced" }, h("p", { class: "group-label", id: "h-unplaced", text: "ohne Ort" }), unplacedList, strip);

  const chip = (label, cls, onclick) => {
    const n = h("span", { class: "n" });
    const btn = h("button", { type: "button", class: "chip", "aria-pressed": "true", onclick }, cls ? h("span", { class: `swatch ${cls}` }) : null, h("span", { text: label }), n);
    return { btn, n };
  };
  const toggle = (arr, i) => {
    // The last pressed chip cannot be released: no chip pressed would mean an empty result
    // that the address could not tell from all chips pressed.
    if (arr[i] && arr.filter(Boolean).length === 1) return;
    arr[i] = !arr[i];
    onChange();
  };
  const originChips = ORIGINS.map((o, i) => chip(o.label, o.cls, () => toggle(state.origins, i)));
  const originGroup = h("section", { class: "group", "aria-labelledby": "h-origin" }, h("p", { class: "group-label", id: "h-origin", text: "Herkunft des Orts" }), h("div", { class: "chips" }, originChips.map((c) => c.btn)));
  const roleChips = ROLES.map((r, i) => chip(r.label, null, () => toggle(state.roles, i)));
  const roleGroup = model.hasRoles ? h("section", { class: "group", "aria-labelledby": "h-role" }, h("p", { class: "group-label", id: "h-role", text: "Rolle des Orts" }), h("div", { class: "chips" }, roleChips.map((c) => c.btn))) : null;

  const band = createTimeBand({
    first: model.first,
    last: model.last,
    onChange: (from, to) => {
      state.from = from;
      state.to = to;
      onChange();
    },
  });
  const timeGroup = h("section", { class: "group", "aria-labelledby": "h-time" }, h("p", { class: "group-label", id: "h-time", text: "Zeitraum" }), band.element);

  const search = h("input", { type: "search", id: "ort-suche", autocomplete: "off", placeholder: "Ort suchen" });
  const hits = h("ul", { class: "search-hits" });
  const picked = h("div", { class: "picked" });
  const placeGroup = h("section", { class: "group search", "aria-labelledby": "h-place" }, h("p", { class: "group-label", id: "h-place" }, h("label", { for: "ort-suche", text: "Ort" })), search, hits, picked);
  search.addEventListener("input", renderHits);

  const provList = h("ul", { class: "prov-list" });
  const provBoxes = new Map();
  for (const [slug, p] of Object.entries(meta.providers ?? {})) {
    const box = h("input", { type: "checkbox", checked: true, "data-key": `prov-${slug}` });
    const n = h("span", { class: "num" });
    box.addEventListener("change", () => {
      const on = [...provBoxes.entries()].filter(([, v]) => v.box.checked).map(([s]) => s);
      state.providers = on.length === provBoxes.size ? null : new Set(on);
      onChange();
    });
    provBoxes.set(slug, { box, n });
    provList.append(h("li", {}, h("label", {}, box, h("span", { text: p.name ?? slug })), n));
  }
  const provGroup = h("section", { class: "group", "aria-labelledby": "h-prov" }, h("p", { class: "group-label", id: "h-prov", text: "Bestand" }), provList);

  const placesList = h("ul", { class: "places-list" });
  const placesMore = h("p", { class: "more" });
  const placesGroup = h("section", { class: "group", "aria-labelledby": "h-orte", id: "orte" }, h("p", { class: "group-label", id: "h-orte", text: "Orte" }), placesList, placesMore);

  const element = h("div", { class: "filterbar" }, countGroup, unplacedGroup, originGroup, roleGroup, timeGroup, placeGroup, provGroup, placesGroup);

  function renderHits() {
    const q = fold(search.value.trim());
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
                    state.place = id;
                    search.value = "";
                    hits.replaceChildren();
                    onChange();
                    picked.querySelector("button")?.focus();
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

  const groupLabel = (g) => `${places[g.place]?.name ?? g.place} · ${g.year !== null ? g.year : years(g.y0, g.y1)}`;

  return {
    element,
    error() {
      countLine.textContent = "Daten nicht geladen";
      countMode.textContent = "";
      reset.hidden = true;
    },
    /** Fill the dynamic parts from a computed view. */
    update(v) {
      const approx = v.approx || (!state.roles.every(Boolean) && v.mode === "bins");
      countLine.textContent = `${approx ? "ungefähr " : ""}${num(v.shown)} von ${num(meta.records)} Datensätzen auf der Karte · ${num(v.unplaced)} ohne Ort`;
      countMode.textContent = v.mode === "points" ? "Eine Marke je Datensatz (gleicher Ort und gleiches Jahr zusammengefasst)" : `Eine Marke je Ort und ${model.binYears === 10 ? "Jahrzehnt" : `${model.binYears} Jahre`}`;
      reset.hidden = !anyFilter(state);

      // Records without a place. Where the whole input has none, the count line says so once and
      // the block stays away (yardstick rule 7: each number once per screen).
      unplacedGroup.hidden = !meta.unplaced;
      if (v.unplacedTimed) {
        unplacedList.replaceChildren(...v.unplacedBy.map((u) => h("li", {}, h("span", { text: u.name }), h("span", { class: "num", text: num(u.n) }))));
        strip.hidden = false;
        drawBars(strip, v.unplacedHist, { first: model.first, step: v.step, from: state.from, to: state.to, single: "--unplaced" });
      } else {
        unplacedList.replaceChildren(h("li", {}, h("span", { text: "insgesamt" }), h("span", { class: "num", text: num(v.unplaced) })));
        strip.hidden = true;
      }

      const mark = (c, on, n, approxN) => {
        c.btn.setAttribute("aria-pressed", String(on));
        c.n.textContent = `${approxN && n ? "~" : ""}${num(n)}`;
      };
      originChips.forEach((c, i) => mark(c, state.origins[i], v.originCounts[i], v.originApprox));
      roleChips.forEach((c, i) => mark(c, state.roles[i], v.roleCounts[i], v.roleApprox));
      band.update(v.hist, v.step, state.from, state.to);

      if (state.place) {
        const p = places[state.place];
        picked.replaceChildren(
          h("span", {}, "Ort: ", h("strong", { text: p.name })),
          h("button", { type: "button", class: "text-btn", text: "Hierher zoomen", onclick: () => onZoomPlace(state.place) }),
          h(
            "button",
            {
              type: "button",
              class: "text-btn",
              text: "Ort entfernen",
              onclick: () => {
                state.place = null;
                onChange();
                search.focus();
              },
            },
          ),
        );
      } else picked.replaceChildren();

      for (const [slug, { box, n }] of provBoxes) {
        box.checked = !state.providers || state.providers.has(slug);
        n.textContent = `${v.providerApprox && v.providerCounts[slug] ? "~" : ""}${num(v.providerCounts[slug] ?? 0)}`;
      }

      // Orte: one button per mark, or per place when there are many marks.
      let items;
      if (v.groups.length <= LIST_PER_MARK_MAX) {
        items = [...v.groups]
          .sort((a, b) => b.n - a.n || a.y - b.y)
          .map((g) => ({
            key: g.key,
            label: groupLabel(g),
            n: g.n,
            current: state.bin === g.bin && (state.year === null || state.year === g.year),
            act: (el) => onOpen(g, el),
          }));
      } else {
        const byPlace = new Map();
        for (const g of v.groups) byPlace.set(g.place, (byPlace.get(g.place) ?? 0) + g.n);
        items = [...byPlace.entries()]
          .sort((a, b) => b[1] - a[1])
          .map(([id, n]) => ({
            key: `place-${id}`,
            label: places[id]?.name ?? id,
            n,
            current: state.place === id,
            act: () => {
              state.place = id;
              onChange();
            },
          }));
      }
      const shownItems = items.slice(0, LIST_SHOWN);
      replaceKeepingFocus(
        placesList,
        shownItems.length
          ? shownItems.map((it) =>
              h(
                "li",
                {},
                h(
                  "button",
                  { type: "button", class: "list-btn", "data-key": it.key, "aria-current": it.current ? "true" : null, onclick: (e) => it.act(e.currentTarget) },
                  h("span", { text: it.label }),
                  h("span", { class: "num", text: `${v.approx ? "~" : ""}${num(it.n)}` }),
                ),
              ),
            )
          : [h("li", { class: "more", text: "Keine Datensätze für diese Auswahl." })],
      );
      placesMore.textContent = items.length > LIST_SHOWN ? `und ${num(items.length - LIST_SHOWN)} weitere` : "";
    },
  };
}
