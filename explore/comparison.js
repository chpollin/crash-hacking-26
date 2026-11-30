import { h, nRecords, num, replaceKeepingFocus } from "../shared/dom.js";

const missing = [
  ["undated", "Undated"],
  ["unplaced", "Without a place"],
  ["neither", "Neither date nor place"],
];

export function comparisonOf(collections, pair) {
  const periods = new Map();
  const columns = pair.map((key, index) => {
    const collection = collections.find(group => group.key === key);
    const coverage = {
      undated: { n: 0, approx: false },
      unplaced: { n: 0, approx: false },
      neither: { n: 0, approx: false },
    };
    for (const period of collection?.children ?? []) {
      const withoutPlace = period.children.find(group => group.key === "unplaced");
      if (withoutPlace) {
        coverage.unplaced.n += withoutPlace.n;
        coverage.unplaced.approx ||= withoutPlace.approx;
      }
      if (period.key === "undated") {
        coverage.undated = period;
        coverage.neither = withoutPlace ?? coverage.neither;
        continue;
      }
      if (!periods.has(period.key)) periods.set(period.key, { key: period.key, label: period.label, cells: [null, null] });
      periods.get(period.key).cells[index] = period;
    }
    return { total: collection?.n ?? 0, approx: collection?.approx ?? false, coverage };
  });
  const timeline = [...periods.values()].sort((a, b) => a.key - b.key);
  const countMax = Math.max(0, ...timeline.flatMap(row => row.cells.map(cell => cell?.n ?? 0)));
  return { columns, timeline, countMax };
}

export function coverageRoute(kind, part) {
  if (kind === "undated") return { exploreDecade: "undated" };
  if (kind === "neither" || part === "undatiert") return { exploreDecade: "undated", explorePlace: "unplaced" };
  if (part === null) return { teil: "unplaced", compareReturnPart: "all" };
  return {};
}

function createTimeline() {
  const axis = h("div", { class: "compare-axis", "aria-hidden": "true" });
  let displayedDomain = null;
  const charts = [0, 1].map(index => {
    const name = h("strong");
    const maxLabel = h("span", { class: "compare-plot-max", "aria-hidden": "true" });
    const readout = h("span", { class: "compare-readout", "aria-live": "polite" });
    const plot = h("button", { type: "button", class: "compare-plot" });
    const canvas = h("div", { class: "compare-plot-area" }, maxLabel, plot);
    return {
      name, maxLabel, readout, plot, bars: new Map(), activeKey: null,
      element: h("div", { class: "compare-series", "data-series": index + 1 }, name, canvas, readout),
    };
  });
  const empty = h("p", { class: "compare-muted", text: "No matching dated records.", hidden: true });
  const element = h("section", { class: "compare-timeline", "aria-label": "Records by decade" }, charts.map(chart => chart.element), axis, empty);

  function update({ labels, timeline, scaleMax, percent, amount, open }) {
    const hasDates = timeline.length > 0;
    axis.hidden = !hasDates;
    empty.hidden = hasDates;
    const first = timeline[0]?.key ?? 0;
    const last = (timeline.at(-1)?.key ?? first) + 10;
    const span = last - first;
    const position = year => 100 * (year - first) / span;
    const domain = `${first}/${last}`;
    if (domain !== displayedDomain) {
      displayedDomain = domain;
      const step = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000].find(value => span / value <= 4) ?? span;
      const tickYears = [first];
      for (let year = Math.ceil(first / step) * step; year <= last; year += step) {
        if (position(year) >= 12) tickYears.push(year);
      }
      axis.replaceChildren(...tickYears.map(year => {
        const tick = h("span", { class: "compare-tick", "data-edge": year === first ? "start" : year === last ? "end" : null, text: year < 0 ? `${-year} BCE` : String(year) });
        tick.style.setProperty("--x", `${position(year)}%`);
        return tick;
      }));
    }

    charts.forEach((chart, index) => {
      const { name, maxLabel, readout, plot, element: series } = chart;
      series.hidden = !hasDates;
      name.textContent = labels[index];
      maxLabel.textContent = percent ? "100%" : num(scaleMax);
      const points = timeline.filter(row => row.cells[index]?.n).map(row => ({
        row, x: position(row.key + 5), ...amount(row.cells[index], index),
      }));
      let active = -1;
      let touchPreview = false;
      const bars = points.map(({ row, x, value }) => {
        const bar = chart.bars.get(row.key) ?? h("span", { class: "compare-mark", "aria-hidden": "true", "data-period": row.key });
        bar.style.setProperty("--x", `${x}%`);
        bar.style.setProperty("--height", `${100 * value / scaleMax}%`);
        return bar;
      });
      plot.setAttribute("aria-label", `${labels[index]} by decade. Use arrow keys to choose a decade, then Enter to open records.`);
      plot.disabled = !points.length;
      plot.style.setProperty("--period-width", `${1000 / span}%`);
      const keys = points.map(point => point.row.key);
      if (keys.length !== chart.bars.size || keys.some(key => !chart.bars.has(key))) {
        chart.bars = new Map(keys.map((key, i) => [key, bars[i]]));
        plot.replaceChildren(...bars);
      }
      readout.textContent = "";
      const select = next => {
        if (active === next) return;
        bars[active]?.removeAttribute("data-active");
        active = next;
        bars[active]?.setAttribute("data-active", "");
        const point = points[active];
        chart.activeKey = point?.row.key ?? null;
        const cell = point?.row.cells[index];
        readout.textContent = point ? `${point.row.label}  ${nRecords(cell.n, cell.approx)}${percent ? ` (${point.text})` : ""}` : "No matching dated records";
      };
      const nearest = event => {
        const bounds = plot.getBoundingClientRect();
        const x = 100 * (event.clientX - bounds.left) / bounds.width;
        let lo = 0;
        let hi = points.length;
        while (lo < hi) {
          const mid = (lo + hi) >>> 1;
          if (points[mid].x < x) lo = mid + 1;
          else hi = mid;
        }
        const before = lo ? x - points[lo - 1].x : Infinity;
        const after = lo < points.length ? points[lo].x - x : Infinity;
        if (Math.min(before, after) > Math.max(500 / span, 1200 / bounds.width)) return -1;
        return before <= after ? lo - 1 : lo;
      };
      plot.onpointermove = event => {
        if (event.pointerType === "mouse") {
          const next = nearest(event);
          if (next >= 0) select(next);
        }
      };
      plot.onpointerdown = event => {
        const next = nearest(event);
        touchPreview = event.pointerType !== "mouse" && next !== active;
        if (next >= 0) select(next);
      };
      plot.onfocus = () => { if (active < 0 && points.length) select(0); };
      plot.onkeydown = event => {
        const keys = { ArrowLeft: active - 1, ArrowRight: active + 1, Home: 0, End: points.length - 1 };
        if (!Object.hasOwn(keys, event.key)) return;
        event.preventDefault();
        select(Math.max(0, Math.min(points.length - 1, keys[event.key])));
      };
      plot.onclick = event => {
        if (event.detail && (nearest(event) < 0 || touchPreview)) return;
        if (active >= 0) open(index, { exploreDecade: points[active].row.key });
      };
      const previous = points.findIndex(point => point.row.key === chart.activeKey);
      if (previous >= 0) select(previous);
      else if (!points.length) {
        chart.activeKey = null;
        readout.textContent = "No matching dated records";
      }
    });
  }
  return { element, update };
}

export function createComparison({ providers, set, open, back }) {
  const title = h("h2", { id: "compare-title", tabindex: "-1", text: "Compare collections" });
  const captions = ["Collection 1", "Collection 2"];
  const choices = captions.map((label, index) => h("select", {
    id: `compare-collection-${index}`,
    "aria-label": label,
    onchange: event => {
      const pair = choices.map(select => select.value);
      pair[index] = event.currentTarget.value;
      set({ comparePair: pair });
    },
  }));
  const percentToggle = h("input", {
    type: "checkbox", "aria-describedby": "compare-scale",
    onchange: event => set({ compareUnits: event.currentTarget.checked ? "percent" : "count" }),
  });
  const navigation = h("div", { class: "explore-path" },
    h("button", { class: "text-btn", type: "button", text: "Browse collections", onclick: back }));
  const controls = h("div", { class: "compare-controls" },
    choices.map((select, index) => h("label", { class: "compare-picker" }, captions[index], select)),
    h("label", { class: "compare-units" }, percentToggle, "Show percentages"));
  const status = h("p", { role: "status", class: "explore-status", hidden: true });
  const periods = h("tbody");
  const coverage = h("tbody");
  const scale = h("p", { class: "compare-scale", id: "compare-scale" });
  const timelineView = createTimeline();
  const availability = h("section", { class: "compare-availability", "aria-label": "Missing date or place" });
  const headings = captions.map(() => h("th", { scope: "col" }));
  const table = h("table", { class: "compare-table", hidden: true },
    h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Period" }), headings)),
    periods, coverage);
  const details = h("details", { class: "compare-data" }, h("summary", { text: "Data table" }), table);
  const figure = h("div", { class: "compare-figure" }, timelineView.element, availability);
  const element = h("section", { "aria-labelledby": title.id, class: "comparison" }, navigation, title, controls, status, scale, figure, details);
  let displayed = null;
  let renderedTable = null;
  let renderTable;
  details.addEventListener("toggle", () => {
    if (details.open) renderTable?.();
  });

  function update(state, collections) {
    const { comparePair: pair, compareUnits, teil } = state;
    const { columns, timeline, countMax } = comparisonOf(collections, pair);
    const summary = columns.map(({ total, approx, coverage }) => [total, approx,
      ...Object.values(coverage).map(cell => [cell.n, cell.approx])]);
    const signature = JSON.stringify([pair, compareUnits, teil, summary,
      timeline.map(row => [row.key, ...row.cells.map(cell => cell && [cell.n, cell.approx])])]);
    if (displayed === signature) return;
    displayed = signature;
    const percent = compareUnits === "percent";
    const scaleMax = percent ? 100 : Math.ceil(countMax);
    const labels = pair.map(key => providers[key].name ?? key);
    const amount = (cell, index) => {
      const column = columns[index];
      const n = cell?.n ?? 0;
      const prefix = cell?.approx || percent && n && column.approx ? "about " : "";
      if (!percent) return { value: n, text: prefix + num(n) };
      if (!column.total) return { value: 0, text: "N/A" };
      const value = 100 * n / column.total;
      const label = value > 0 && value < 0.1 ? "<0.1%" : `${value.toLocaleString("en", { maximumFractionDigits: 1 })}%`;
      return { value, text: prefix + label };
    };
    choices.forEach((select, index) => {
      if (!select.options.length) {
        select.replaceChildren(...Object.entries(providers).map(([value, provider]) => h("option", { value, text: provider.name ?? value })));
      }
      for (const option of select.options) option.disabled = option.value === pair[1 - index];
      select.value = pair[index];
      headings[index].textContent = labels[index];
    });
    percentToggle.checked = percent;
    const empty = columns.every(column => !column.total);
    const message = empty ? "Neither collection has records that match the current filters." : "";
    if (status.textContent !== message) status.textContent = message;
    status.hidden = !empty;
    details.hidden = empty;
    figure.hidden = empty;
    scale.hidden = empty || !percent;
    scale.textContent = "Percent of all matching records in each collection, including undated records.";
    if (empty) return;
    const openGroup = (index, patch) => open(pair[index], patch);
    timelineView.update({ labels, timeline, scaleMax, percent, amount, open: openGroup });

    function resultButton(label, index, cell, patch, key, text) {
      return h("button", {
        type: "button", class: "compare-value", "data-key": key,
        "aria-label": `${labels[index]}, ${label}: ${percent ? text : nRecords(cell.n, cell.approx)}`,
        onclick: () => openGroup(index, patch),
        text,
      });
    }
    function cellFor(label, index, cell, patch, key) {
      const { text } = amount(cell, index);
      if (!cell?.n) return h("td", { text });
      return h("td", {}, resultButton(label, index, cell, patch, `table-${key}-${index}`, text));
    }

    replaceKeepingFocus(availability, [
      h("p", { class: "compare-availability-title", text: "Missing date or place" }),
      h("table", { class: "compare-coverage-grid" },
        h("thead", {}, h("tr", {}, h("td"), labels.map(text => h("th", { scope: "col", text })))),
        h("tbody", {},
          h("tr", {}, h("th", { scope: "row", text: "Matching records" }), columns.map(column =>
            h("td", { text: `${column.approx ? "about " : ""}${num(column.total)}` }))),
          missing.map(([key, label]) => h("tr", {}, h("th", { scope: "row", text: label }), columns.map((column, index) => {
            const cell = column.coverage[key];
            const { text } = amount(cell, index);
            return h("td", {}, cell.n ? resultButton(label, index, cell, coverageRoute(key, teil), `${key}-${index}`, text) : text);
          }))))),
      h("p", { class: "compare-note", text: "Records missing both count in the first two categories." }),
    ]);

    renderTable = () => {
      if (renderedTable === signature) return;
      renderRows(periods, coverage, { columns, labels, timeline, teil, cellFor, openGroup });
      renderedTable = signature;
      table.hidden = false;
      if (percent) table.setAttribute("aria-describedby", scale.id);
      else table.removeAttribute("aria-describedby");
    };
    if (details.open) renderTable();
    else table.hidden = renderedTable !== signature;
  }
  return { element, title, update };
}

function renderRows(periods, coverage, { columns, labels, timeline, teil, cellFor, openGroup }) {
  replaceKeepingFocus(periods, [
    h("tr", { class: "compare-section-start" }, h("th", { scope: "row", text: "Matching records" }), columns.map((column, index) =>
      column.total ? h("td", {}, h("button", {
        type: "button", class: "compare-value", "data-key": `total-${index}`,
        "aria-label": `${labels[index]}, ${nRecords(column.total, column.approx)}`,
        text: `${column.approx ? "about " : ""}${num(column.total)}`,
        onclick: () => openGroup(index, {}),
      })) : h("td", { text: "0" }))),
    ...timeline.map((row, index) => {
      const previous = timeline[index - 1]?.key;
      const century = Math.floor(row.key / 100);
      return h("tr", { class: century !== Math.floor(previous / 100) ? "compare-period compare-section-start" : "compare-period" },
        h("th", { scope: "row", text: row.label }), row.cells.map((cell, index) =>
          cellFor(row.label, index, cell, { exploreDecade: row.key }, row.key)));
    }),
  ]);
  replaceKeepingFocus(coverage, [
    h("tr", { class: "compare-section-start" }, h("th", { colspan: 3, scope: "rowgroup", text: "Missing date or place" })),
    ...missing.map(([key, label]) => h("tr", {}, h("th", { scope: "row", text: label }), columns.map((column, index) =>
      cellFor(label, index, column.coverage[key], coverageRoute(key, teil), key)))),
    h("tr", {}, h("td", { colspan: 3, class: "compare-note", text: "Records with neither a date nor a place also count in both rows above." })),
  ]);
}
