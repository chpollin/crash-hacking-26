import { h, token } from "../shared/dom.js";
import { getBasemap } from "../workspace/geography-canvas.js";
import { itinerary, regestUrl } from "./charlemagne.js";

const { stations, window: [west, south, east, north] } = itinerary;
const corners = [[west, north], [east, north], [east, south], [west, south]];
const timestamp = (date) => Date.parse(date + "T00:00:00Z");
const first = Math.min(...stations.map(stop => timestamp(stop.from)));
const last = Math.max(...stations.map(stop => timestamp(stop.to)));
const heightForTime = time => (time - first) / Math.max(1, last - first);
const heightFor = date => heightForTime(timestamp(date));
const shortMonth = new Intl.DateTimeFormat("en", { month: "short", timeZone: "UTC" });
const floor = ({ lon, lat }) => [lon, lat, 0];
const cityPoints = [...new Set(stations.map(({ place }) => place))].map((place) =>
  stations.filter((stop) => stop.place === place));

function chartProjection(width, height, map) {
  const raw = (lon, lat, time) => {
    const x = (lon - west) / (east - west);
    const z = (north - lat) / (north - south);
    return map ? [x, 1.28 * z] : [x + 0.43 * z, 0.62 * z - 0.18 * x - time];
  };
  const points = corners.flatMap(([lon, lat]) => [raw(lon, lat, 0), raw(lon, lat, 1)]);
  const minX = Math.min(...points.map(([x]) => x));
  const maxX = Math.max(...points.map(([x]) => x));
  const minY = Math.min(...points.map(([, y]) => y));
  const maxY = Math.max(...points.map(([, y]) => y));
  const scale = Math.min((width - 76) / (maxX - minX), (height - 72) / (maxY - minY));
  const horizontal = map ? scale : Math.min((width - 76) / (maxX - minX), scale * 1.34);
  return (lon, lat, time) => {
    const [x, y] = raw(lon, lat, time);
    return [
      width / 2 + (x - (minX + maxX) / 2) * horizontal,
      height / 2 + 17 + (y - (minY + maxY) / 2) * scale,
    ];
  };
}

function relatedObject(object) {
  const url = new URL("../", import.meta.url);
  url.search = new URLSearchParams({ view: "explore", scope: "search", q: "Karl der Große", record: object.id });
  return h("div", { class: "itinerary-object" },
    h("img", { alt: "", width: 96, height: 96,
      src: new URL(`../assets/charlemagne/${object.id}.webp`, import.meta.url),
      onerror: (event) => event.currentTarget.remove() }),
    h("div", {},
      h("strong", { class: "itinerary-object-label", text: "Later depiction" }),
      h("a", { href: url.href, lang: "de", text: object.title }),
      h("p", {}, `${object.institution} · ${object.date} · `,
        h("a", { href: object.rightsUrl, text: object.rights }))));
}

export function renderItinerary({ container, view, station: stationId, onStation, onExit, exitHref, signal }) {
  const perspective = view === "map" ? "map" : "cube";
  let station = stations.find(stop => stop.id === stationId) ?? stations.find(stop => stop.id === itinerary.defaultStation);
  let basemap;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const plot = canvas.getContext("2d");
  const marks = h("div", { class: "itinerary-marks", role: "group", "aria-label": "Select a plotted station" });
  const stage = h("div", { class: "itinerary-stage", hidden: !plot }, canvas, marks);
  const caption = h("figcaption", { id: "itinerary-caption", text: plot
    ? perspective === "cube"
      ? "Height shows dates and pale lines link events to the map. Dotted links show the order of places, and numbered brackets show date ranges."
      : "Stations at the same place share a marker. Dotted links show their order. Choose a station in the list to see its date."
    : "The figure could not be drawn. Choose a station to read its source and date." });
  const list = h("ol", { class: "itinerary-stations" });
  const detail = h("section", { class: "itinerary-detail", "aria-live": "polite", "aria-labelledby": "station-detail-title" });
  const exit = h("a", { href: exitHref, text: "Exit itinerary", onclick(event) {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    onExit();
  } });
  container.replaceChildren(h("section", { class: "itinerary", "aria-labelledby": "itinerary-title" },
    h("header", { class: "itinerary-intro" },
      h("h2", { id: "itinerary-title", text: "Charlemagne’s journey to Rome" }), exit),
    h("div", { class: "itinerary-layout" },
      h("figure", { "aria-labelledby": "itinerary-caption" }, stage, caption),
      h("div", { class: "itinerary-reading" },
        h("section", { "aria-labelledby": "station-list-title" }, h("h3", { id: "station-list-title", text: "Stations" }), list),
        detail)),
    h("footer", { class: "itinerary-footer" },
      h("a", { href: "?view=explore&scope=search&q=Karl+der+Gro%C3%9Fe", text: "Find Charlemagne in Kulturpool" }),
      h("a", { href: "https://itinerary-query.de/itinerar-liste/?id=1", text: "Read the full itinerary" }),
      h("a", { href: "https://www.naturalearthdata.com/", text: "Natural Earth basemap" }))));

  function select(next) {
    if (next === station) return;
    station = next;
    renderSelection();
    renderPlot();
    onStation(station.id);
  }

  const stationButtons = stations.map((stop, index) => {
    const button = h("button", { type: "button", onclick: () => select(stop) },
      h("span", { class: "itinerary-number", text: index + 1, "aria-hidden": "true" }),
      h("span", { class: "itinerary-stop" },
        h("strong", { text: stop.event }),
        h("span", { text: stop.date })));
    list.append(h("li", {}, button));
    return button;
  });

  function renderSelection() {
    stationButtons.forEach((button, index) => {
      button.setAttribute("aria-pressed", String(stations[index] === station));
    });
    const source = h("a", { href: regestUrl(station.regest), text: "Read the source summary" });
    const object = station.object;
    detail.replaceChildren(
      h("h3", { id: "station-detail-title", text: station.event }),
      h("p", { class: "itinerary-date", text: `${station.place} · ${station.date} ${itinerary.year}` }),
      h("p", { text: station.summary }),
      ...(station.dating ? [h("p", { class: "itinerary-dating", text: station.dating })] : []),
      h("p", {}, source, " · Regesta Imperii I, no. " + station.regest),
      ...(object ? [relatedObject(object)] : []),
    );
  }

  function markFor(group, label) {
    return h("button", { type: "button", class: "itinerary-marker",
      "aria-label": label, title: label, onclick: () => select(group.includes(station) ? station : group[0]) });
  }

  const cubeMarks = stations.map((stop, index) => ({
    group: [stop], text: String(index + 1), button: markFor([stop], `${stop.event}, ${stop.date}`),
  }));
  const mapMarks = cityPoints.map((group) => ({
    group, text: group.map(stop => stations.indexOf(stop) + 1).join("–"),
    button: markFor(group, group.length > 1 ? `${group[0].place}, ${group.length} events` : group[0].event),
  }));

  function path(points, { color, width = 1, dash = [], fill } = {}) {
    plot.beginPath();
    points.forEach(([x, y], i) => i ? plot.lineTo(x, y) : plot.moveTo(x, y));
    if (fill) {
      plot.closePath();
      plot.fillStyle = token(fill);
      plot.fill();
    }
    if (color) {
      plot.strokeStyle = token(color);
      plot.lineWidth = width;
      plot.setLineDash(dash);
      plot.stroke();
      plot.setLineDash([]);
    }
  }

  function paintFloor(project) {
    const frame = corners.map(([lon, lat]) => project(lon, lat, 0));
    path(frame, { color: "--map-line", fill: "--floor" });
    if (!basemap) return;
    const [x, y] = project(0, 0, 0);
    const [eastX, eastY] = project(1, 0, 0);
    const [northX, northY] = project(0, 1, 0);
    const [a, b, c, d] = [eastX - x, eastY - y, northX - x, northY - y];
    const scale = Math.sqrt(Math.abs(a * d - b * c));
    plot.save();
    plot.clip();
    plot.transform(a, b, c, d, x, y);
    // The geographic backdrop shows coastlines and rivers, without modern borders.
    for (const [outline, color, weight] of [basemap.layers[0], basemap.layers[2]]) {
      plot.strokeStyle = token(color);
      plot.lineWidth = weight / scale;
      plot.stroke(outline);
    }
    plot.restore();
  }

  function paintAxis(project, width) {
    const top = corners.map(([lon, lat]) => project(lon, lat, 1));
    const base = corners.map(([lon, lat]) => project(lon, lat, 0));
    path([...top, top[0]], { color: "--hairline" });
    base.forEach((point, index) => path([point, top[index]], { color: index ? "--hairline" : "--map-line" }));
    plot.font = `500 12px ${token("--font-ui")}`;
    plot.textAlign = "right";
    plot.textBaseline = "middle";
    plot.fillStyle = token("--muted");
    const month = new Date(first);
    month.setUTCDate(1);
    if (month.getTime() < first) month.setUTCMonth(month.getUTCMonth() + 1);
    const firstTick = month.getTime();
    while (month.getTime() <= last) {
      if (width >= 440 || month.getTime() === firstTick || month.getUTCMonth() % 3 === 0) {
        const [x, y] = project(west, north, heightForTime(month.getTime()));
        path([[x - 4, y], [x, y]], { color: "--map-line" });
        plot.fillText(shortMonth.format(month), x - 8, y);
      }
      month.setUTCMonth(month.getUTCMonth() + 1);
    }
    plot.textAlign = "left";
    plot.fillText("AD " + itinerary.year, top[0][0] + 8, top[0][1] - 12);
  }

  function renderPlot() {
    if (!plot || stage.hidden) return;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (width <= 72 || height <= 72) return;
    const dpr = devicePixelRatio || 1;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    plot.setTransform(dpr, 0, 0, dpr, 0, 0);
    const map = perspective === "map";
    const project = chartProjection(width, height, map);
    const pointFor = (stop, time) => project(stop.lon, stop.lat, time);
    const markerPoint = (stop) => pointFor(stop, map ? 0 : (heightFor(stop.from) + heightFor(stop.to)) / 2);
    paintFloor(project);
    if (!map) paintAxis(project, width);
    // Connecting the floor projections keeps undated intervals from acquiring an apparent day.
    path(cityPoints.map(([stop]) => project(...floor(stop))), { color: "--muted", width: 1.5, dash: [3, 5] });
    if (!map) for (const stop of stations) {
      const point = pointFor(stop, 0);
      const start = pointFor(stop, heightFor(stop.from));
      const end = pointFor(stop, heightFor(stop.to));
      path([point, start], { color: "--hairline" });
      if (stop.from !== stop.to) {
        const color = stop === station ? "--accent-text" : "--muted";
        path([start, end], { color, width: 1.5 });
        for (const [x, y] of [start, end]) path([[x - 4, y], [x + 4, y]], { color });
      }
    }
    const activeMarks = map ? mapMarks : cubeMarks;
    const occupied = [];
    // Keep neighbouring places and simultaneous date ranges independently selectable.
    // The short leader ends at the original projection when a label needs to move.
    function placeLabel(x, y, w, h, dx, dy) {
      const gap = 4;
      const candidates = [[dx, dy], [-w - 8, 0], [w + 8, 0],
        [0, -h - 8], [0, h + 8], [-w - 8, -h - 8], [w + 8, h + 8]];
      for (const [shiftX, shiftY] of candidates) {
        const cx = Math.max(w / 2 + gap, Math.min(width - w / 2 - gap, x + shiftX));
        const cy = Math.max(h / 2 + gap, Math.min(height - h / 2 - gap, y + shiftY));
        const box = { left: cx - w / 2, right: cx + w / 2, top: cy - h / 2, bottom: cy + h / 2 };
        if (occupied.some(b => box.left < b.right + gap && box.right + gap > b.left
          && box.top < b.bottom + gap && box.bottom + gap > b.top)) continue;
        occupied.push(box);
        if (Math.abs(cx - x) > w / 2 || Math.abs(cy - y) > h / 2) {
          path([[x, y], [cx, cy]], { color: "--muted" });
          plot.fillStyle = token("--ink");
          plot.fillRect(x - 1.5, y - 1.5, 3, 3);
        }
        return [cx, cy];
      }
      return [x, y];
    }
    activeMarks.forEach(({ group, text, button }) => {
      const stop = group[0];
      const [x, y] = markerPoint(stop);
      const offset = !map && stop.from !== stop.to ? -18 : 0;
      button.textContent = map ? text + " " + stop.place : text;
      const [cx, cy] = placeLabel(x, y, button.offsetWidth, button.offsetHeight, offset, 0);
      button.style.insetInlineStart = cx + "px";
      button.style.insetBlockStart = cy + "px";
      button.setAttribute("aria-pressed", String(group.includes(station)));
    });
    if (map) return;
    for (const [stop] of cityPoints) {
      const [x, y] = project(...floor(stop));
      plot.font = `650 13px ${token("--font-ui")}`;
      const [cx, cy] = placeLabel(x, y, plot.measureText(stop.place).width, 16, 0, 15);
      plot.textAlign = "center";
      plot.textBaseline = "middle";
      plot.fillStyle = token("--ink");
      plot.fillText(stop.place, cx, cy);
    }
  }

  renderSelection();
  if (!plot) return;
  marks.replaceChildren(...(perspective === "cube" ? cubeMarks : mapMarks).map(({ button }) => button));
  renderPlot();
  const resize = new ResizeObserver(renderPlot);
  resize.observe(stage);
  const cleanup = () => resize.disconnect();
  signal?.addEventListener("abort", cleanup, { once: true });
  getBasemap().then(value => {
    if (signal?.aborted || !stage.isConnected) return;
    basemap = value;
    renderPlot();
  });
  return cleanup;
}
