import { dateRoles, originName, placeRoles, roleLabel } from "./labels.js";
import { fitCanvas, h, icon, num, token, years } from "../shared/dom.js";
import { HOME_WINDOW } from "../shared/state.js";
import { createProjection } from "../geo/projection.js";
import { clamp, CUBE_CAMERA, DEG, getBasemap, paintGeographyFrame, pickGeographyMark, START_CAMERA, windowFor }
  from "./geography-canvas.js";
import { activePlaceRole, eligiblePlaces, eligibleTime } from "./selection.js";

const PAGE_SIZE = 24;
const roleName = role => roleLabel(placeRoles, role);
const datingRoleName = role => roleLabel(dateRoles, role);
const collectionOrder = (a, b) => a.collectionId.localeCompare(b.collectionId);

export function geographyGroups(index, work, result, cube) {
  const groups = new Map();
  const shown = new Set();
  let first = Infinity;
  let last = -Infinity;
  for (const claim of eligiblePlaces(index, work, result)) {
    const time = cube ? index.objects.get(claim.id)?.time : null;
    if (cube && !eligibleTime(time, work.includeProposed)) continue;
    const key = JSON.stringify(cube ? [claim.placeId, time.start, time.end] : [claim.placeId]);
    let group = groups.get(key);
    if (!group) {
      group = {
        key, placeId: claim.placeId, label: claim.label ?? claim.placeId, lat: claim.lat, lon: claim.lon,
        start: cube ? time.start : null, end: cube ? time.end : null, parts: new Map(), ids: new Set(),
      };
      groups.set(key, group);
    }
    let part = group.parts.get(claim.collectionId);
    if (!part) {
      part = { collectionId: claim.collectionId, ids: new Set(), claims: [] };
      group.parts.set(claim.collectionId, part);
    }
    part.ids.add(claim.id);
    part.claims.push(claim);
    part.proposed ||= claim.status === "proposed" || claim.identityStatus === "proposed" ||
      (cube && time.status === "proposed");
    group.ids.add(claim.id);
    shown.add(claim.id);
    if (cube) {
      first = Math.min(first, time.start);
      last = Math.max(last, time.end);
    }
  }
  return {
    groups: [...groups.values()].sort((a, b) => a.label.localeCompare(b.label) || a.start - b.start || a.end - b.end),
    shown,
    domain: first === Infinity ? null : [first, last],
  };
}

function spanText(group) {
  return group.start == null ? "" : ` (${years(group.start, group.end)})`;
}

function objectCount(count) {
  return `${num(count)} ${count === 1 ? "object" : "objects"}`;
}

function button(text, onclick, name) {
  return h("button", { type: "button", text, "aria-label": name, onclick });
}

function tool(name, label, action) {
  return h("button", { type: "button", "aria-label": label, "data-tip": label, onclick: action }, icon(name));
}

function addSourceLines(container, claims) {
  const origins = new Set();
  const statements = new Set();
  const identities = new Set();
  const reviews = new Set();
  const coordinates = new Set();
  for (const claim of claims) {
    origins.add(originName(claim.origin));
    statements.add(claim.status ?? "Unknown");
    identities.add(claim.identityStatus ?? "Unknown");
    reviews.add(claim.review === true ? "Verified by a person" : "No recorded human verification");
    if (claim.coordinateSource) coordinates.add(claim.coordinateSource);
  }
  const facts = [
    ["Statement status", statements],
    ["Identity status", identities],
    ["Review", reviews],
    ...(coordinates.size ? [["Coordinates", coordinates]] : []),
  ];
  container.append(h("dl", { class: "wg-evidence" }, facts.flatMap(([label, values]) => [
    h("dt", { text: label }), h("dd", { text: [...values].join(", ") }),
  ])));
  const roles = [...new Set(claims.map((claim) => roleName(claim.role)))];
  return `${roles.join(", ")} (${[...origins].map((origin) => origin.toLowerCase()).join(", ")} evidence)`;
}

export function renderGeography(ctx) {
  const { container, catalog, index, result, work, view, signal } = ctx;
  const isCube = view === "cube";
  const { groups, shown, domain } = geographyGroups(index, work, result, isCube);
  const name = isCube ? "Space-time cube" : "Map";
  const placeRole = activePlaceRole(work);
  const roleIsSelectable = result.parts.size > 0 && (result.parts.size === 1 || work.connection?.kind !== "place");
  const roleOptions = ["depicted", "creation", "publication", "current", "all"];
  const collections = new Map(catalog.collections.map((entry) => [entry.id, entry]));
  const collectionName = (id) => collections.get(id)?.name ?? id;
  const color = (id) => {
    const value = collections.get(id)?.color;
    return /^#[0-9a-f]{6}$/i.test(value ?? "") ? value : token("--accent");
  };
  const swatch = (id) => {
    const el = h("span", { class: "wg-swatch", "aria-hidden": "true" });
    el.style.backgroundColor = color(id);
    return el;
  };
  const chart = h("div", { class: "wg-scene", tabindex: 0, role: "group", "aria-label":
    `${name}. Use Page Up and Page Down to move between groups, Enter to open a group, arrow keys to rotate, plus and minus to zoom.` });
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tooltip = h("p", { class: "wg-tooltip", id: "wg-tooltip", role: "tooltip", hidden: true });
  const focus = h("section", { class: "wg-focus", "aria-labelledby": "wg-focus-title", hidden: true });
  const status = h("div", { class: "visually-hidden", role: "status" });
  const defaultCamera = isCube ? CUBE_CAMERA : START_CAMERA;
  const camera = { ...defaultCamera };
  const startingWindow = work.window ?? HOME_WINDOW;
  let projection = createProjection(startingWindow);
  const projected = groups.map((group) => ({ group, parts: [...group.parts.values()].sort(collectionOrder) }));
  const spatial = new Map();
  for (const entry of projected) {
    const { placeId, lon, lat } = entry.group;
    if (!spatial.has(placeId)) spatial.set(placeId, { placeId, lon, lat, entries: [] });
    spatial.get(placeId).entries.push(entry);
  }
  const places = new Map();
  for (const group of groups) {
    if (!isCube) {
      places.set(group.placeId, group);
      continue;
    }
    let place = places.get(group.placeId);
    if (!place) {
      place = { key: JSON.stringify([group.placeId]), placeId: group.placeId, label: group.label,
        parts: new Map(), ids: new Set(), start: null, end: null };
      places.set(group.placeId, place);
    }
    for (const { collectionId, ids, claims } of group.parts.values()) {
      if (!place.parts.has(collectionId)) place.parts.set(collectionId, { collectionId, ids: new Set(), claims: [] });
      const part = place.parts.get(collectionId);
      for (const id of ids) {
        part.ids.add(id);
        place.ids.add(id);
      }
      for (const claim of claims) part.claims.push(claim);
    }
  }
  const counts = new Map([...result.parts].map(([id]) => [id, new Set()]));
  for (const entry of projected) {
    for (const part of entry.parts) {
      if (!counts.has(part.collectionId)) counts.set(part.collectionId, new Set());
      const ids = counts.get(part.collectionId);
      for (const id of part.ids) ids.add(id);
    }
  }
  const maxTotal = projected.reduce((max, entry) =>
    Math.max(max, entry.parts.reduce((sum, part) => sum + part.ids.size, 0)), 1);
  let basemap = null;
  let frameId;
  let screen = [];
  let listPage = 0;
  let keyboardIndex = -1;
  let focused = null;
  let opener = null;

  function groupName(group) {
    return `${group.label}${spanText(group)}`;
  }

  function markLabel(group, part = null) {
    const subset = part ? [part] : [...group.parts.values()].sort(collectionOrder);
    return `${groupName(group)}, ${objectCount(part?.ids.size ?? group.ids.size)}. ${subset.map(({ collectionId, ids }) =>
      `${collectionName(collectionId)} (${num(ids.size)})`).join(", ")}`;
  }

  function setupFrame() {
    frameId = null;
    const { ctx: paint, w, ht } = fitCanvas(canvas);
    if (!paint || !w || !ht) return;
    const moving = isCube && dragged && pointers.size > 0 && projected.length > 1000;
    screen = paintGeographyFrame(paint, {
      w, ht, projection, camera, isCube, domain, basemap, moving, spatial, places, maxTotal, focused, color,
    });
  }

  function redraw() {
    frameId ??= requestAnimationFrame(setupFrame);
  }

  function hideTip() {
    tooltip.hidden = true;
    chart.removeAttribute("aria-describedby");
  }

  function showTip(group, part, x, y) {
    tooltip.textContent = markLabel(group, part);
    tooltip.hidden = false;
    tooltip.style.left = `${clamp(x + 10, 4, Math.max(4, chart.clientWidth - tooltip.offsetWidth - 4))}px`;
    tooltip.style.top = `${clamp(y - tooltip.offsetHeight - 8, 4, Math.max(4, chart.clientHeight - tooltip.offsetHeight - 4))}px`;
    chart.setAttribute("aria-describedby", "wg-tooltip");
  }

  function closeFocus() {
    focus.hidden = true;
    focused = null;
    ctx.setFocus(null);
    const restore = opener?.isConnected ? opener : chart;
    restore.focus({ preventScroll: true });
    redraw();
  }

  function openGroup(group, part, trigger, moveFocus = true, savedIds = null) {
    const membership = part?.ids ?? group.ids;
    const ids = savedIds ? savedIds.filter((id) => membership.has(id)) : [...membership];
    if (!ids.length) return;
    const selection = { ids, label: groupName(group), groupKey: group.key, placeId: group.placeId,
      collectionId: part?.collectionId, view };
    const close = tool("close", "Close", closeFocus);
    opener = trigger;
    focused = { group, part };
    if (!savedIds) ctx.setFocus(selection);
    hideTip();
    const selectedIds = new Set(ids);
    const parts = (part ? [part] : [...group.parts.values()].sort(collectionOrder)).map((entry) => ({
      ...entry,
      ids: savedIds ? new Set([...entry.ids].filter((id) => selectedIds.has(id))) : entry.ids,
    })).filter((entry) => entry.ids.size > 0);
    const claims = parts.flatMap((entry) => entry.claims).filter((claim) => selectedIds.has(claim.id));
    const details = h("div", { class: "wg-facts" });
    const sourceSummary = addSourceLines(details, claims);
    if (isCube) {
      const dateRoles = new Set();
      const rawDates = new Set();
      const dateStatuses = new Set();
      const dateOrigins = new Set();
      for (const id of ids) {
        const time = index.objects.get(id)?.time;
        dateRoles.add(datingRoleName(time?.role));
        if (time?.status) dateStatuses.add(time.status);
        dateOrigins.add(originName(time?.origin));
        if (time?.raw) rawDates.add(time.raw);
      }
      details.append(h("dl", { class: "wg-evidence" },
        h("dt", { text: "Dating role" }), h("dd", { text: [...dateRoles].join(", ") }),
        h("dt", { text: "Dating status" }), h("dd", { text: [...dateStatuses].join(", ") || "Unknown" }),
        h("dt", { text: "Dating origin" }), h("dd", { text: [...dateOrigins].join(", ") }),
        h("dt", { text: "Original dates" }), h("dd", { text: [...rawDates].join(", ") || "No value supplied" })));
    }
    const breakdown = h("ul", { class: "wg-breakdown", role: "list" }, parts.map((entry) =>
      h("li", {}, swatch(entry.collectionId), h("span", { text: collectionName(entry.collectionId) }),
        h("strong", { text: num(entry.ids.size) }))));
    const actions = h("div", { class: "wg-actions" },
      button("View in Explorer", () => ctx.openFocus(selection)),
      button("Save to basket", () => { ctx.mark(ids); status.textContent = `${objectCount(ids.length)} in the basket`; }),
      (part || (isCube && group.key !== places.get(group.placeId).key)) &&
        button("View entire place", () => openGroup(places.get(group.placeId), null, opener)));
    focus.replaceChildren(
      h("div", { class: "wg-focus-head" }, h("h2", { id: "wg-focus-title", text: selection.label }), close),
      h("p", { text: objectCount(ids.length) }), breakdown,
      h("p", { class: "wg-source-summary", text: sourceSummary }),
      h("details", {}, h("summary", { text: isCube ? "Place and date evidence" : "Place evidence" }), details), actions,
    );
    focus.hidden = false;
    if (moveFocus) close.focus({ preventScroll: true });
    redraw();
  }

  const legend = h("details", { class: "wg-legend" },
    h("summary", { text: "Legend" }),
    h("div", { class: "wg-legend-content" },
      h("p", { text: isCube ? "Height shows year. Mark size shows object count." : "Linear height in objects per place" }),
      !roleIsSelectable && h("p", { text: `Place role: ${placeRole === "all" ? "All explicit roles" : roleName(placeRole)}` }),
      h("ul", { class: "wg-breakdown", role: "list" }, [...counts].sort(([a], [b]) => collectionName(a).localeCompare(collectionName(b)))
        .map(([id, ids]) => h("li", {}, swatch(id), h("span", { text: collectionName(id) }), h("strong", { text: num(ids.size) })))),
      work.includeProposed && h("p", { text: "Dashed outlines include proposed evidence." }),
      h("a", { href: "https://www.naturalearthdata.com/", text: "Basemap: Natural Earth" })),
  );
  const groupRows = h("ul", { class: "wg-rows", role: "list" });
  const groupPager = h("div", { class: "wg-actions wg-pager" });
  const groupList = h("details", { class: "wg-list" },
    h("summary", { text: isCube ? `Place and date groups (${num(groups.length)})` : `Places (${num(groups.length)})` }),
    groupRows, groupPager);

  function renderGroupList(moveFocus) {
    const start = listPage * PAGE_SIZE;
    const rows = groups.slice(start, start + PAGE_SIZE).map((group) => {
      const row = button(`${groupName(group)}, ${objectCount(group.ids.size)}`, (event) => openGroup(group, null, event.currentTarget));
      row.dataset.tip = markLabel(group);
      const parts = [...group.parts.values()].sort(collectionOrder);
      return h("li", {}, row, h("div", { class: "wg-segments" }, parts.map((part) => {
        const segment = button(`${collectionName(part.collectionId)} (${num(part.ids.size)})`,
          (event) => openGroup(group, part, event.currentTarget));
        segment.dataset.tip = markLabel(group, part);
        segment.prepend(swatch(part.collectionId));
        return segment;
      })));
    });
    groupRows.replaceChildren(...rows);
    if (groups.length > PAGE_SIZE) {
      const prev = button("Previous", () => { listPage -= 1; renderGroupList(true); });
      const next = button("Next", () => { listPage += 1; renderGroupList(true); });
      prev.disabled = start === 0;
      next.disabled = start + PAGE_SIZE >= groups.length;
      groupPager.replaceChildren(prev, h("span", { text: `${num(start + 1)}–${num(Math.min(start + PAGE_SIZE, groups.length))}` }), next);
    }
    if (moveFocus) groupRows.querySelector("button")?.focus();
  }
  groupList.addEventListener("toggle", () => {
    if (groupList.open && !groupRows.childElementCount) renderGroupList(false);
    // Keep an existing selection available while the list takes the same space.
    // Opening a row shows that row's focus above the still-open list.
    if (focused) focus.hidden = groupList.open;
  });

  function change({ yaw = 0, pitch = 0, zoom = 1 }) {
    camera.yaw += yaw;
    camera.pitch = clamp(camera.pitch + pitch, 8 * DEG, 72 * DEG);
    camera.zoom = clamp(camera.zoom * zoom, 0.55, 5);
    hideTip();
    redraw();
  }

  const fit = () => {
    projection = createProjection(windowFor(groups, startingWindow));
    Object.assign(camera, defaultCamera);
    redraw();
  };
  const cameraTools = h("div", { class: "wg-actions wg-camera", role: "group", "aria-label": "Camera controls" },
    button("↶", () => change({ yaw: -15 * DEG }), "Rotate left"),
    button("↷", () => change({ yaw: 15 * DEG }), "Rotate right"),
    button("↑", () => change({ pitch: 8 * DEG }), "Tilt up"),
    button("↓", () => change({ pitch: -8 * DEG }), "Tilt down"),
    tool("plus", "Zoom in", () => change({ zoom: 1.25 })),
    tool("minus", "Zoom out", () => change({ zoom: 0.8 })),
  );
  const fitButton = button("Fit selection", fit);
  fitButton.className = "wg-fit";

  const pointers = new Map();
  let dragged = false;
  function spacing() {
    const [a, b] = pointers.values();
    return Math.hypot(a.x - b.x, a.y - b.y);
  }
  canvas.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    canvas.setPointerCapture(event.pointerId);
    if (pointers.size === 0) dragged = false;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY, dx: 0, dy: 0 });
  });
  canvas.addEventListener("pointermove", (event) => {
    const p = pointers.get(event.pointerId);
    if (p) {
      const span = pointers.size === 2 ? spacing() : 0;
      const dx = event.clientX - p.x;
      const dy = event.clientY - p.y;
      p.x = event.clientX;
      p.y = event.clientY;
      p.dx += dx;
      p.dy += dy;
      if (!dragged && pointers.size < 2 && Math.hypot(p.dx, p.dy) < 4) return;
      const deltaX = dragged ? dx : p.dx;
      const deltaY = dragged ? dy : p.dy;
      dragged = true;
      if (span > 0) change({ zoom: spacing() / span });
      else change({ yaw: deltaX * 0.006, pitch: deltaY * 0.006 });
      return;
    }
    if (event.pointerType === "touch") return;
    const mark = pickGeographyMark(screen, event.offsetX, event.offsetY);
    canvas.classList.toggle("wg-pointing", Boolean(mark));
    if (mark) showTip(mark.group, mark.part, event.offsetX, event.offsetY);
    else hideTip();
  });
  canvas.addEventListener("pointerup", (event) => {
    if (!pointers.delete(event.pointerId) || pointers.size) return;
    if (dragged) return redraw();
    const mark = pickGeographyMark(screen, event.offsetX, event.offsetY);
    if (mark) openGroup(mark.group, mark.part, chart);
  });
  canvas.addEventListener("pointercancel", (event) => {
    if (pointers.delete(event.pointerId) && !pointers.size) redraw();
  });
  canvas.addEventListener("pointerleave", hideTip);
  canvas.addEventListener("wheel", (event) => {
    event.preventDefault();
    change({ zoom: Math.exp(clamp(-event.deltaY * 0.002, -0.5, 0.5)) });
  }, { passive: false });
  chart.addEventListener("blur", hideTip);
  chart.addEventListener("keydown", (event) => {
    const changes = {
      ArrowLeft: { yaw: -15 * DEG }, ArrowRight: { yaw: 15 * DEG },
      ArrowUp: { pitch: 8 * DEG }, ArrowDown: { pitch: -8 * DEG },
      "+": { zoom: 1.25 }, "=": { zoom: 1.25 }, "-": { zoom: 0.8 },
    };
    if (Object.hasOwn(changes, event.key)) change(changes[event.key]);
    else if (event.key === "Home") fit();
    else if ((event.key === "PageDown" || event.key === "PageUp") && groups.length) {
      keyboardIndex = keyboardIndex < 0 ? (event.key === "PageDown" ? 0 : groups.length - 1)
        : (keyboardIndex + (event.key === "PageDown" ? 1 : -1) + groups.length) % groups.length;
      const group = groups[keyboardIndex];
      const mark = screen.find((entry) => entry.group === group);
      showTip(group, null, mark?.top.x ?? 10, mark?.top.y ?? 50);
      status.textContent = markLabel(group);
    } else if (event.key === "Enter" && keyboardIndex >= 0) openGroup(groups[keyboardIndex], null, chart);
    else if (event.key === "Escape" && !tooltip.hidden) hideTip();
    else return;
    event.preventDefault();
  });

  const missing = () => ctx.openFocus({
    ids: [...result.ids].filter((id) => !shown.has(id)),
    label: isCube ? "Objects outside the cube" : "Objects outside the map",
  });
  const coverage = h("p", { class: "wg-coverage", text: `${num(shown.size)} of ${objectCount(result.ids.size)} shown` });
  const changeRole = (event) => {
    const role = event.currentTarget.value;
    const next = {
      ...work,
      placeRole: role,
      connection: work.connection?.kind === "place" ? { ...work.connection, role } : work.connection,
    };
    ctx.changePlaceRole(next);
  };
  const roleSelector = roleIsSelectable && h("div", { class: "wg-role" },
    h("label", { for: "wg-place-role", text: "Place role" }),
    h("select", { id: "wg-place-role", onchange: changeRole }, roleOptions.map((role) => h("option", {
      value: role,
      text: role === "all" ? "All explicit roles" : roleName(role),
      selected: role === (roleOptions.includes(placeRole) ? placeRole : "all"),
    }))),
  );
  const summary = h("div", { class: "wg-summary" }, coverage, groups.length ? legend : null, roleSelector, ctx.searchBackLink);
  const stage = h("section", { class: "wg-stage", "aria-label": name }, summary, status, focus);
  if (groups.length) {
    chart.append(canvas, tooltip);
    stage.append(chart, cameraTools, fitButton, groupList);
    if (shown.size < result.ids.size) summary.append(button("Unplotted objects", missing));
  } else {
    const emptyText = !result.ids.size ? ctx.searchScope ? "No objects match this search."
      : "Choose collections to see their objects here." : isCube
      ? "No objects have eligible coordinates and a finite dating range for this view."
      : "No objects have eligible coordinates for the selected place role.";
    stage.append(h("div", { class: "wg-empty" },
      h("p", { text: emptyText + (roleIsSelectable ? " Choose another place role or inspect the objects in Explorer." : "") }),
      result.ids.size ? button("View in Explorer", missing)
        : ctx.searchScope ? null : button("Choose collections", () => ctx.showCollections()),
    ));
  }
  stage.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !focus.hidden && !event.defaultPrevented) {
      event.preventDefault();
      closeFocus();
    }
  });
  container.replaceChildren(stage);
  const saved = ctx.focus;
  if (saved?.groupKey || saved?.placeId) {
    const group = groups.find((candidate) => candidate.key === saved.groupKey) ?? places.get(saved.placeId);
    const part = group?.parts.get(saved.collectionId);
    if (group && (!saved.collectionId || part)) openGroup(group, part, chart, false, saved.ids);
  }
  const resize = new ResizeObserver(redraw);
  if (groups.length) {
    resize.observe(chart);
    redraw();
    getBasemap().then((data) => {
      if (signal?.aborted || !stage.isConnected) return;
      basemap = data;
      redraw();
    });
  }
  return () => {
    resize.disconnect();
    cancelAnimationFrame(frameId);
  };
}
