import { h } from "../shared/dom.js";

const catalogue = new URL("./charlemagne-works.json", import.meta.url);
const siteRoot = new URL("../", import.meta.url);
const search = new URLSearchParams({ view: "explore", scope: "search", q: "Karl der Große" });
const searchUrl = "?" + search;
const svgNamespace = "http://www.w3.org/2000/svg";
const corners = [[-1,-1], [1,-1], [1,1], [-1,1]];
const rotationStep = Math.PI / 9;

function dated(work) {
  return Number.isFinite(work.min) && Number.isFinite(work.max);
}

function picture(work, alt, onerror) {
  return h("img", {
    src: new URL(work.thumbnail || work.image, siteRoot).href,
    alt, decoding: "async", draggable: "false", onerror,
  });
}

function displaySelection(panel, work) {
  const params = new URLSearchParams(search);
  params.set("record", work.id);
  const title = h("h4", { text: work.title });
  const image = picture(work, work.title, event => {
    event.currentTarget.replaceWith(h("span", { class: "karl-missing", text: "Image unavailable" }));
  });
  const caption = [work.date || "Undated", work.museum].filter(Boolean).join(" — ");
  const rightsLabel = work.rightsLabel || (new URL(work.rights).pathname.startsWith("/publicdomain/mark/")
    ? "Public Domain Mark" : "Image rights");
  const links = h("div", { class: "karl-links" },
    h("a", { href: work.source, text: "Source record" }),
    h("a", { href: work.rights, text: rightsLabel }),
    h("a", { href: "?" + params, text: "Open in Explore" }));
  panel.replaceChildren(h("div", { class: "karl-detail-image" }, image),
    h("div", { class: "karl-detail-copy" }, title,
      h("p", { text: caption }),
      work.relation === "Catalogue subject" && h("p", { text: "The catalogue lists Charlemagne as a subject." }),
      work.credit && work.credit !== work.museum && h("p", { text: work.credit }), links));
}

function rotateWithPointer(stage, rotate) {
  let drag;
  let suppressClick = false;
  stage.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0) return;
    drag = { id: event.pointerId, x: event.clientX, moved: false };
    suppressClick = false;
  });
  stage.addEventListener("pointermove", event => {
    if (!drag || drag.id !== event.pointerId || !event.buttons) return;
    const dx = event.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < 5) return;
    drag.moved = true;
    stage.setPointerCapture(event.pointerId);
    rotate(dx * Math.PI / Math.max(180, stage.clientWidth / 2));
    drag.x = event.clientX;
  });
  function end(event) {
    if (drag?.id !== event.pointerId) return;
    suppressClick = drag.moved;
    drag = null;
  }
  stage.addEventListener("pointerup", end);
  stage.addEventListener("pointercancel", end);
  stage.addEventListener("click", event => {
    if (suppressClick && event.detail) {
      event.stopPropagation();
      suppressClick = false;
    }
  }, true);
}

function drawCube(root, controls, works) {
  const timed = works.filter(dated);
  const undated = works.filter(work => !dated(work));
  const min = Math.min(...timed.map(work => work.min));
  const max = Math.max(...timed.map(work => work.max));
  const yearHeight = year => min === max ? 50 : 82 - 64 * (year - min) / (max - min);
  const detail = h("div", { class: "karl-detail", "aria-live": "polite" });
  const select = h("select", { class: "karl-select", "aria-label": "Select a work" });
  for (const [label, group] of [["Dated works", timed], ["Undated works", undated]]) {
    if (group.length) select.append(h("optgroup", { label },
      group.map(work => h("option", { value: work.id, text: work.title }))));
  }

  const stage = h("div", { class: "karl-stage", tabindex: "0", role: "group",
    "aria-label": "Charlemagne image cube. Use left and right arrow keys to rotate." });
  const wire = document.createElementNS(svgNamespace, "svg");
  wire.setAttribute("class", "karl-wire");
  wire.setAttribute("viewBox", "0 0 100 100");
  wire.setAttribute("preserveAspectRatio", "none");
  wire.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svgNamespace, "path");
  wire.append(path);
  const range = h("div", { class: "karl-range", "aria-hidden": "true", hidden: true });
  const tiles = timed.map((work, index) => {
    const radius = Math.sqrt((index + .5) / timed.length);
    const phase = index * Math.PI * (3 - Math.sqrt(5));
    const button = h("button", { type: "button", class: "karl-tile", tabindex: "-1",
      title: work.title, "aria-label": work.title, onclick: () => choose(work) },
      picture(work, "", event => { event.currentTarget.parentElement.hidden = true; }));
    return { work, x: radius * Math.cos(phase), z: radius * Math.sin(phase), button };
  });
  const undatedButtons = undated.map(work => h("button", {
    class: "karl-undated-tile", type: "button", title: work.title, "aria-label": work.title,
    onclick: () => choose(work),
  }, picture(work, "", event => { event.currentTarget.parentElement.hidden = true; })));
  const undatedRow = h("div", { class: "karl-undated", role: "group", "aria-label": "Undated works" },
    h("span", { text: "Undated" }), ...undatedButtons);
  let angle = .43;
  let selected;
  function projection(x, z) {
    return { x: x * Math.cos(angle) - z * Math.sin(angle), depth: x * Math.sin(angle) + z * Math.cos(angle) };
  }
  function paint() {
    const faces = [18, 82].map(height => corners.map(([x, z]) => {
      const point = projection(x, z);
      return (51 + point.x * 29) + "," + (height + point.depth * 6);
    }));
    path.setAttribute("d", faces.map(face => "M" + face.join(" L") + " Z").join(" ")
      + faces[0].map((point, index) => " M" + point + " L" + faces[1][index]).join(""));
    for (const { work, x, z, button } of tiles) {
      const point = projection(x, z);
      const left = 51 + point.x * 36;
      const active = selected === work;
      button.style.left = left + "%";
      button.style.top = yearHeight((work.min + work.max) / 2) + "%";
      button.style.zIndex = active ? 200 : 10 + Math.round((point.depth + 1) * 45);
      button.setAttribute("aria-pressed", String(active));
      if (active && work.min < work.max) {
        range.style.left = left + "%";
        range.style.top = yearHeight(work.max) + "%";
        range.style.height = (yearHeight(work.min) - yearHeight(work.max)) + "%";
      }
    }
    range.hidden = !selected || !dated(selected) || selected.min === selected.max;
  }
  function rotate(amount) {
    angle += amount;
    paint();
  }
  function choose(work) {
    selected = work;
    select.value = work.id;
    undatedButtons.forEach((button, index) => button.setAttribute("aria-pressed", String(undated[index] === work)));
    displaySelection(detail, work);
    paint();
  }
  select.addEventListener("change", () => choose(works.find(work => work.id === select.value)));
  stage.addEventListener("keydown", event => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    rotate(event.key === "ArrowLeft" ? -rotationStep : rotationStep);
  });
  rotateWithPointer(stage, rotate);
  stage.append(wire, range, ...tiles.map(tile => tile.button));
  for (const year of new Set([min, max])) {
    if (!Number.isFinite(year)) continue;
    stage.append(h("span", { class: "karl-year", style: "top:" + yearHeight(year) + "%", text: String(year) }));
  }
  const turns = h("div", { class: "karl-turns" },
    h("button", { type: "button", class: "karl-turn", "aria-label": "Rotate left", title: "Rotate left", text: "↶", onclick: () => rotate(-rotationStep) }),
    h("button", { type: "button", class: "karl-turn", "aria-label": "Rotate right", title: "Rotate right", text: "↷", onclick: () => rotate(rotationStep) }));
  const instructions = timed.length
    ? "Height follows the catalogue date. Date ranges sit at their midpoint. Drag to rotate."
    : "The catalogue gives no dates for these works.";
  root.replaceChildren(h("div", { class: "karl-heading" }, h("h3", { text: "Charlemagne in the collections" }), timed.length ? turns : null),
    timed.length ? stage : null, undated.length ? undatedRow : null,
    h("p", { class: "karl-note", text: instructions }));
  controls.replaceChildren(select, detail);
  controls.hidden = false;
  choose(works.find(work => work.id === "127023c9-4579-4255-85e8-5b27357eebce") || works[0]);
}

export function charlemagneCube() {
  const root = h("figure", { class: "karl-cube", "aria-label": "Charlemagne in the collections", "aria-busy": "true" },
    h("p", { text: "Loading collection images…" }));
  const controls = h("div", { class: "karl-controls", hidden: true });
  const ready = fetch(catalogue).then(response => {
    if (!response.ok) throw new Error("Image catalogue unavailable");
    return response.json();
  }).then(works => {
    if (!Array.isArray(works) || !works.length) throw new Error("Empty image catalogue");
    drawCube(root, controls, works);
    return controls.querySelector(".karl-detail-image img")?.decode().catch(() => {});
  }).catch(() => {
    root.replaceChildren(h("p", { text: "Collection images could not be loaded." }),
      h("a", { href: searchUrl, text: "Explore the catalogue records" }));
  }).finally(() => root.removeAttribute("aria-busy"));
  return { figure: root, controls, ready };
}
