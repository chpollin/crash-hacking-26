import { dateRoles, originName, placeRoles, roleLabel, yearText } from "./labels.js";
import { fitCanvas, h, icon, num, token, years } from "../shared/dom.js";
import { bookmarkButton } from "./bookmark.js";
import { HOME_WINDOW } from "../shared/state.js";
import { createProjection, outsideDirection } from "../geo/projection.js";
import { clamp, CUBE_CAMERA, DEG, getBasemap, paintGeographyFrame, pickGeographyMark, START_CAMERA, ticksFor, windowFor }
  from "./geography-canvas.js";
import { activePlaceRole } from "./selection.js";
import { cubeYearFilter, geographyGroups, sharedPlaceRecords } from "./geography-model.js";
import { cubeFloorControl, renderCategoryCube } from "./category-cube.js";
import { renderCorrespondenceCube } from "./correspondence-cube.js";

export { geographyGroups } from "./geography-model.js";

const PAGE_SIZE = 24;
const roleName = role => roleLabel(placeRoles, role);
const datingRoleName = role => roleLabel(dateRoles, role);
const collectionOrder = (a, b) => a.collectionId.localeCompare(b.collectionId);
const WORLD_WINDOW = [-180, -90, 180, 90];
const directions = {
  N: ["↑", "North"], NE: ["↗", "Northeast"], E: ["→", "East"], SE: ["↘", "Southeast"],
  S: ["↓", "South"], SW: ["↙", "Southwest"], W: ["←", "West"], NW: ["↖", "Northwest"],
};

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
  const requested = ctx.geographyOptions ?? {};
  if (isCube && requested.floor === "types") return renderCategoryCube(ctx);
  if (isCube && requested.floor === "correspondence") return renderCorrespondenceCube(ctx);
  const options = isCube ? { ...requested, ...cubeYearFilter(requested) } : requested;
  const manualYears = isCube && (requested.from != null || requested.to != null);
  const resetYears = () => ctx.changeGeographyOptions({ cubeFrom: null, cubeTo: null });
  const { groups, shown, plottable, availableByCollection, availableByPlace, groupCollections, domain, fullDomain, known, proposals, dated } =
    geographyGroups(index, work, result, isCube, options);
  if (isCube && requested.floor === "auto" && result.ids.size && !plottable.size) {
    return renderCategoryCube({
      ...ctx,
      changeGeographyOptions: options => ctx.changeGeographyOptions({ cubeFloor: "types", ...options }),
    });
  }
  const hidden = new Set(options.hiddenCollections ?? []);
  const name = isCube ? "Space-time cube" : "Map";
  const placeRole = activePlaceRole(work);
  const roleIsSelectable = result.parts.size > 0 && (result.parts.size === 1 || work.connection?.kind !== "place");
  const roleOptions = [...Object.keys(placeRoles), "all"];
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
    `${name}. Use Page Up and Page Down to move between groups, Enter to open a group, arrow keys to ${isCube ? "rotate" : "pan"}, plus and minus to zoom.` });
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tooltip = h("p", { class: "wg-tooltip", id: "wg-tooltip", role: "tooltip", hidden: true });
  const focus = h("section", { class: "wg-focus", "aria-labelledby": "wg-focus-title", hidden: true });
  const status = h("div", { class: "visually-hidden", role: "status" });
  const defaultCamera = isCube ? CUBE_CAMERA : START_CAMERA;
  const savedCamera = options.camera;
  const camera = { ...defaultCamera, ...savedCamera?.angles };
  const startingWindow = work.window ?? HOME_WINDOW;
  let projection = createProjection(savedCamera?.window ?? startingWindow);
  const projected = groups.map(group => ({
    group, parts: [...group.parts.values()].sort(collectionOrder),
    slots: [...(groupCollections.get(group.key) ?? [])].sort((a, b) => a.localeCompare(b)),
  }));
  const placeKey = group => group.unknownProposal ? JSON.stringify([group.placeId, "unknown-role"]) : group.placeId;
  const spatial = new Map();
  for (const entry of projected) {
    const { lon, lat } = entry.group;
    const placeId = placeKey(entry.group);
    if (!spatial.has(placeId)) spatial.set(placeId, { placeId, lon, lat, entries: [] });
    spatial.get(placeId).entries.push(entry);
  }
  const places = new Map();
  for (const group of groups) {
    const key = placeKey(group);
    if (!isCube) {
      places.set(key, group);
      continue;
    }
    let place = places.get(key);
    if (!place) {
      place = { key: group.unknownProposal ? key : JSON.stringify([group.placeId]), placeId: group.placeId,
        unknownProposal: group.unknownProposal, label: group.label,
        parts: new Map(), ids: new Set(), start: null, end: null };
      places.set(key, place);
    }
    for (const { collectionId, ids, claims, proposed } of group.parts.values()) {
      if (!place.parts.has(collectionId)) place.parts.set(collectionId, { collectionId, ids: new Set(), claims: [] });
      const part = place.parts.get(collectionId);
      part.proposed ||= proposed;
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
  const maxTotal = groups.reduce((max, group) => Math.max(max, group.ids.size), 1);
  const maxPlaceTotal = [...availableByPlace.values()].reduce((max, ids) => Math.max(max, ids.size), 1);
  let basemap = null;
  let frameId;
  let screen = [];
  let listPage = 0;
  let keyboardIndex = -1;
  let focused = null;
  let connectionOverlay = null;
  let opener = null;
  let perspective = ["orbit", "top", "time"].includes(savedCamera?.perspective) ? savedCamera.perspective : "orbit";
  let tipGroup = null;
  let tipPart = null;
  let listDirection = "";
  let listRegion;
  let basemapLoad;
  const axisLabels = new Map();
  const offscreen = h("div", { class: "wg-offscreen", role: "group", "aria-label": "Places beyond the map region" });

  function groupName(group) {
    return `${group.label}${spanText(group)}${group.unknownProposal ? " · Place proposal" : ""}`;
  }

  function markLabel(group, part = null) {
    const subset = part ? [part] : [...group.parts.values()].sort(collectionOrder);
    const timeLabel = group.start == null ? "" : ` Catalogue ${group.start === group.end ? "year" : "interval"} ${years(group.start, group.end)}.`;
    return `${groupName(group)}, ${objectCount(part?.ids.size ?? group.ids.size)}.${timeLabel} ${subset.map(({ collectionId, ids }) =>
      `${collectionName(collectionId)} (${num(ids.size)})`).join(", ")}`;
  }

  function setupFrame() {
    frameId = null;
    const { ctx: paint, w, ht } = fitCanvas(canvas);
    if (!paint || !w || !ht) return;
    const moving = isCube && dragged && pointers.size > 0 && projected.length > 1000;
    const topView = isCube && perspective === "top";
    const activePlace = topView && focused ? places.get(placeKey(focused.group)) : null;
    const highlight = activePlace ? { group: activePlace, part: activePlace.parts.get(focused.part?.collectionId) } : focused;
    screen = paintGeographyFrame(paint, {
      w, ht, projection, camera, isCube, domain, basemap, moving, spatial, places,
      maxTotal: topView ? maxPlaceTotal : maxTotal, focused: highlight, color, topView, clipGeography: true,
      connectionOverlay: focus.hidden ? null : connectionOverlay,
      timeAxis: ticks => {
        let next = ht - 12;
        const step = 18;
        for (const [i, { year, x, y }] of ticks.entries()) {
          const label = axisLabels.get(year);
          if (!label) continue;
          const top = clamp(y, 22 + (ticks.length - i - 1) * step, next);
          label.style.setProperty("--wg-axis-x", `${clamp(x - 9, 43, w - 4)}px`);
          label.style.setProperty("--wg-axis-y", `${top}px`);
          next = top - step;
        }
      },
    });
  }

  function redraw() {
    frameId ??= requestAnimationFrame(setupFrame);
  }

  function rememberCamera() {
    ctx.saveGeographyCamera?.({ angles: { ...camera }, window: projection.win, perspective });
  }

  function hideTip() {
    tooltip.hidden = true;
    tipGroup = tipPart = null;
    canvas.classList.remove("wg-pointing");
    chart.removeAttribute("aria-describedby");
  }

  function showTip(group, part, x, y) {
    if (tipGroup !== group || tipPart !== part) {
      tipGroup = group;
      tipPart = part;
      tooltip.replaceChildren(
        h("strong", { text: group.label }),
        group.start != null && h("span", { text: `Catalogue ${group.start === group.end ? "year" : "interval"} ${years(group.start, group.end)}` }),
        h("span", { text: part
          ? `${objectCount(part.ids.size)} · ${collectionName(part.collectionId)}`
          : objectCount(group.ids.size) }),
        group.unknownProposal && h("span", { text: "Place proposal · role unknown" }),
      );
    }
    tooltip.hidden = false;
    tooltip.style.left = `${clamp(x + 10, 4, Math.max(4, chart.clientWidth - tooltip.offsetWidth - 4))}px`;
    const above = y - tooltip.offsetHeight - 8;
    tooltip.style.top = `${clamp(above >= 4 ? above : y + 12, 4, Math.max(4, chart.clientHeight - tooltip.offsetHeight - 4))}px`;
    chart.setAttribute("aria-describedby", "wg-tooltip");
  }

  function closeFocus() {
    focus.hidden = true;
    groupList.hidden = false;
    focused = null;
    connectionOverlay = null;
    ctx.setFocus(null);
    const restore = opener?.isConnected ? opener : chart;
    restore.focus({ preventScroll: true });
    redraw();
  }

  function openGroup(group, part, trigger, moveFocus = true, savedIds = null) {
    const membership = part?.ids ?? group.ids;
    const ids = savedIds ? savedIds.filter((id) => membership.has(id)) : [...membership];
    if (!ids.length) return;
    const point = spatial.get(placeKey(group));
    if (moveFocus && point && directionOf(point)) {
      const { lon, lat } = point;
      changeWindow([lon - 14, Math.max(-90, lat - 8), lon + 14, Math.min(90, lat + 8)]);
    }
    const selection = { ids, label: groupName(group), groupKey: group.key, placeId: group.placeId,
      collectionId: part?.collectionId, view };
    const close = tool("close", "Close", closeFocus);
    opener = trigger;
    focused = { group, part };
    connectionOverlay = null;
    if (!savedIds) ctx.setFocus(selection);
    hideTip();
    const selectedIds = new Set(ids);
    const connections = placeConnections(group, selectedIds);
    const parts = (part ? [part] : [...group.parts.values()].sort(collectionOrder)).map((entry) => ({
      ...entry,
      ids: savedIds ? new Set([...entry.ids].filter((id) => selectedIds.has(id))) : entry.ids,
    })).filter((entry) => entry.ids.size > 0);
    const claims = parts.flatMap((entry) => entry.claims).filter((claim) => selectedIds.has(claim.id));
    const single = ids.length === 1 ? index.objects.get(ids[0]) : null;
    if (single) {
      openSingleObject(single, group, part, selection, claims, close, connections);
      focus.hidden = false;
      if (groupList.open) groupList.hidden = true;
      if (moveFocus) close.focus({ preventScroll: true });
      redraw();
      return;
    }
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
      button("View objects", () => ctx.openFocus(selection)),
      bookmarkButton({ ...ctx, ids, onChange: saved => {
        status.textContent = `${objectCount(ids.length)} ${saved ? "saved to" : "removed from"} basket`;
      } }),
      (part || (isCube && group.key !== places.get(placeKey(group)).key)) &&
        button(`All objects in ${group.label}`, () => openGroup(places.get(placeKey(group)), null, opener)));
    focus.replaceChildren(
      h("div", { class: "wg-focus-head" }, h("h2", { id: "wg-focus-title", text: selection.label }), close),
      actions,
      h("p", { text: objectCount(ids.length) }), breakdown,
      h("p", { class: "wg-source-summary", text: group.unknownProposal ? "Place role unknown" : sourceSummary }),
      h("details", {}, h("summary", { text: isCube ? "Place and date evidence" : "Place evidence" }), details),
      connections,
    );
    focus.hidden = false;
    if (groupList.open) groupList.hidden = true;
    if (moveFocus) close.focus({ preventScroll: true });
    redraw();
  }

  function placeConnections(group, ids) {
    const connections = sharedPlaceRecords(group, ids, places.values());
    if (!connections.length) return null;
    const rows = connections.map(({ place, ids }) => {
      const label = `${group.label} and ${place.label}`;
      return h("li", {}, button(`${place.label} · ${objectCount(ids.length)}`,
        () => ctx.openFocus({ label, ids, view })));
    });
    return h("details", { class: "wg-connections", ontoggle: event => {
      if (!event.currentTarget.isConnected) return;
      connectionOverlay = event.currentTarget.open ? {
        source: placeKey(group), targets: new Set(connections.map(({ place }) => placeKey(place))),
      } : null;
      redraw();
    } },
    h("summary", { text: `Shared catalogue records (${num(connections.length)} ${connections.length === 1 ? "place" : "places"})` }),
    h("p", { class: "wg-source-summary", text: "A line joins places listed in the same catalogue records." }),
    h("ul", { role: "list" }, rows));
  }

  function openSingleObject(row, group, part, selection, claims, close, connections) {
    const institution = collectionName(row.collectionId);
    const role = group.unknownProposal ? "Place role unknown" : [...new Set(claims.map(claim => roleName(claim.role)))].join(", ");
    const provenance = [...new Set(claims.map(claim => originName(claim.origin)))].join(", ");
    const imageSlot = h("div", { class: "wg-single-preview", hidden: true });
    const bookmark = bookmarkButton({ ...ctx, ids: [row.id],
      onChange: saved => { status.textContent = saved ? "Saved to basket" : "Removed from basket"; } });
    const entire = places.get(placeKey(group));
    const evidence = h("p", { class: "wg-source-summary", text: `${role} · ${group.unknownProposal ? "Proposed match" : provenance}` });
    focus.replaceChildren(
      h("div", { class: "wg-focus-head" }, h("h2", { id: "wg-focus-title", text: row.title || "Untitled object" }), close),
      h("p", { text: institution }),
      h("p", { text: `${group.label} · ${yearText(row.time)}` }),
      evidence,
      imageSlot,
      h("div", { class: "wg-actions" },
        button("View object", () => ctx.openFocus({ ...selection, recordId: row.id })), bookmark,
        (part || group.key !== entire.key) && entire.ids.size > 1
          && button(`All objects in ${group.label}`, () => openGroup(entire, null, opener))),
      connections,
    );
    Promise.all([ctx.loadDetail(row), import("./record-detail.js")]).then(([detail, { recordPreview }]) => {
      if (signal?.aborted || !imageSlot.isConnected || !detail) return;
      const references = new Set(claims.map(claim => claim.ref).filter(Boolean));
      const wording = [...new Set((detail.places ?? [])
        .filter(claim => references.has(claim.ref) && claim.value)
        .map(claim => claim.value))];
      if (wording.length) evidence.append(h("span", { class: "wg-place-wording", text: wording.join(" · ") }));
      const preview = recordPreview(detail, { ...row, collectionName: institution });
      if (preview) {
        imageSlot.append(preview);
        imageSlot.hidden = false;
      }
    }).catch(() => {
      // The title, institution and plotted evidence are already available from the index.
    });
  }

  const legend = h("details", { class: "wg-legend" },
    h("summary", { text: "Legend" }),
    h("div", { class: "wg-legend-content" },
      h("p", { text: isCube ? "A dot marks a single year. A line shows a date interval. An arrowhead indicates that the interval continues beyond the selected years. Dot size shows the object count." : "Circle area shows object count per place. Small counts have a minimum visible size." }),
      !isCube && h("p", { text: "Counts include places outside the current view. Fit selection brings them into view." }),
      !roleIsSelectable && h("p", { text: `Place role: ${placeRole === "all" ? "All explicit roles" : roleName(placeRole)}` }),
      h("ul", { class: "wg-breakdown", role: "list" }, [...counts].sort(([a], [b]) => collectionName(a).localeCompare(collectionName(b)))
        .map(([id, ids]) => h("li", {}, swatch(id), h("span", { text: collectionName(id) }), h("strong", { text: num(ids.size) })))),
      (work.includeProposed || options.unknownPlaceProposals) && h("p", { text: "Dashed outlines indicate proposed evidence." }),
      h("a", { href: "https://www.naturalearthdata.com/", text: "Basemap: Natural Earth" })),
  );
  const groupRows = h("ul", { class: "wg-rows", role: "list" });
  const groupPager = h("div", { class: "wg-actions wg-pager" });
  const groupSearch = h("input", { type: "search", placeholder: "Find a place", "aria-label": "Find a place", oninput: () => {
    listPage = 0;
    renderGroupList(false);
  } });
  const directionFilter = button("Show all places", () => {
    listDirection = "";
    listPage = 0;
    renderGroupList(false);
    groupSearch.focus();
  });
  directionFilter.hidden = true;
  const groupList = h("details", { class: "wg-list" },
    h("summary", { text: isCube ? `Place and date groups (${num(groups.length)})` : `Places (${num(groups.length)})` }),
    directionFilter, groupSearch, groupRows, groupPager);

  function directionOf(place, window = projection.win) {
    const center = (window[0] + window[2]) / 2;
    const lon = place.lon + 360 * Math.round((center - place.lon) / 360);
    return outsideDirection(window, lon, place.lat);
  }

  function updateOffscreen() {
    const markers = new Map();
    for (const point of spatial.values()) {
      const direction = directionOf(point);
      if (!direction) continue;
      if (!markers.has(direction)) markers.set(direction, { places: new Set(), ids: new Set() });
      const marker = markers.get(direction);
      const place = places.get(point.placeId);
      marker.places.add(place.placeId);
      for (const id of place.ids) marker.ids.add(id);
    }
    offscreen.replaceChildren(...Object.entries(directions).flatMap(([direction, [arrow, label]]) => {
      const marker = markers.get(direction);
      if (!marker) return [];
      const count = marker.places.size;
      const description = `${label}: ${num(count)} ${count === 1 ? "place" : "places"}, ${objectCount(marker.ids.size)}`;
      return h("button", { class: `wg-offscreen-${direction.toLowerCase()}`, "aria-label": description, "data-tip": description,
        type: "button", text: `${arrow} ${num(count)}`, onclick: () => {
          listDirection = direction;
          listRegion = projection.win;
          listPage = 0;
          groupSearch.value = "";
          groupList.open = true;
          renderGroupList(false);
          groupSearch.focus();
        } });
    }));
    offscreen.hidden = !offscreen.childElementCount;
  }

  function loadRegionBasemap() {
    const world = projection.win.some((bound, i) => i < 2 ? bound < HOME_WINDOW[i] : bound > HOME_WINDOW[i]);
    const request = getBasemap(world);
    if (basemapLoad === request) return;
    basemapLoad = request;
    basemap = null;
    request.then(data => {
      if (signal?.aborted || !stage.isConnected || basemapLoad !== request) return;
      basemap = data;
      redraw();
    });
  }

  function changeWindow(window) {
    projection = createProjection(window);
    updateExtentButtons();
    updateOffscreen();
    loadRegionBasemap();
    if (isCube) setPerspective(perspective);
    else {
      Object.assign(camera, defaultCamera);
      rememberCamera();
      hideTip();
      redraw();
    }
  }

  function renderGroupList(moveFocus) {
    const start = listPage * PAGE_SIZE;
    const query = groupSearch.value.trim().toLocaleLowerCase();
    directionFilter.hidden = !listDirection;
    const matches = groups.filter(group => (!listDirection || directionOf(group, listRegion) === listDirection)
      && (!query || groupName(group).toLocaleLowerCase().includes(query)));
    const rows = matches.slice(start, start + PAGE_SIZE).map((group) => {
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
    groupRows.replaceChildren(...(rows.length ? rows : [h("li", { text: "No matching places." })]));
    groupPager.replaceChildren();
    if (matches.length > PAGE_SIZE) {
      const prev = button("Previous", () => { listPage -= 1; renderGroupList(true); });
      const next = button("Next", () => { listPage += 1; renderGroupList(true); });
      prev.disabled = start === 0;
      next.disabled = start + PAGE_SIZE >= matches.length;
      groupPager.replaceChildren(prev, h("span", { text: `${num(start + 1)}–${num(Math.min(start + PAGE_SIZE, matches.length))}` }), next);
    }
    if (moveFocus) groupRows.querySelector("button")?.focus();
  }
  groupList.addEventListener("toggle", () => {
    if (groupList.open && !groupRows.childElementCount) renderGroupList(false);
    // Keep the selected group available while the list occupies the detail area.
    if (focused && !groupList.hidden) {
      focus.hidden = groupList.open;
      redraw();
    }
  });

  function change({ yaw = 0, pitch = 0, zoom = 1, panX = 0, panY = 0, anchor = null }) {
    if ((yaw || pitch) && perspective !== "orbit") {
      if (perspective === "top") Object.assign(camera, { yaw: CUBE_CAMERA.yaw, pitch: CUBE_CAMERA.pitch });
      perspective = "orbit";
      updatePerspective();
    }
    camera.yaw += yaw;
    if (pitch) camera.pitch = clamp(camera.pitch + pitch, 0, 72 * DEG);
    const nextZoom = clamp(camera.zoom * zoom, 0.55, 5);
    if (nextZoom !== camera.zoom) {
      const target = anchor ?? { x: chart.clientWidth / 2, y: chart.clientHeight / 2 };
      const factor = 1 - nextZoom / camera.zoom;
      camera.panX += factor * (target.x - chart.clientWidth / 2 - camera.panX);
      camera.panY += factor * (target.y - chart.clientHeight / 2 - camera.panY);
    }
    camera.zoom = nextZoom;
    camera.panX += panX;
    camera.panY += panY;
    rememberCamera();
    hideTip();
    redraw();
  }

  const fit = () => {
    changeWindow(windowFor(groups, startingWindow));
  };
  const perspectiveAngles = {
    orbit: { yaw: CUBE_CAMERA.yaw, pitch: CUBE_CAMERA.pitch },
    top: { yaw: 0, pitch: 90 * DEG },
    time: { yaw: 0, pitch: 0 },
  };
  const perspectiveButtons = new Map();
  function updatePerspective() {
    chart.parentElement?.classList.toggle("wg-top-view", perspective === "top");
    const planar = !isCube || perspective === "top";
    chart.setAttribute("aria-label", `${name}. Use Page Up and Page Down to move between ${planar ? "places" : "groups"}, Enter to open, arrow keys to ${planar ? "pan" : "rotate"}, plus and minus to zoom.`);
    keyboardIndex = -1;
    for (const [view, control] of perspectiveButtons) control.setAttribute("aria-pressed", String(view === perspective));
  }
  function setPerspective(view) {
    perspective = view;
    Object.assign(camera, defaultCamera, perspectiveAngles[view]);
    rememberCamera();
    updatePerspective();
    hideTip();
    redraw();
  }
  const perspectives = isCube && h("div", { class: "wg-perspectives", role: "group", "aria-label": "Perspective" },
    [["orbit", "3D"], ["top", "From above"], ["time", "Time axis"]].map(([view, label]) => {
      const control = button(label, () => setPerspective(view));
      perspectiveButtons.set(view, control);
      return control;
    }));
  const europeButton = button("Europe", () => changeWindow(HOME_WINDOW));
  const worldButton = button("World", () => changeWindow(WORLD_WINDOW));
  function updateExtentButtons() {
    europeButton.setAttribute("aria-pressed", String(projection.win.every((bound, i) => bound === HOME_WINDOW[i])));
    worldButton.setAttribute("aria-pressed", String(projection.win.every((bound, i) => bound === WORLD_WINDOW[i])));
  }
  const cameraTools = h("div", { class: "wg-actions wg-camera", role: "group", "aria-label": "Camera controls" },
    perspectives,
    isCube && h("div", { class: "wg-orbit-tools" },
      button("↶", () => change({ yaw: -15 * DEG }), "Rotate left"),
      button("↷", () => change({ yaw: 15 * DEG }), "Rotate right"),
      button("↑", () => change({ pitch: 8 * DEG }), "Tilt up"),
      button("↓", () => change({ pitch: -8 * DEG }), "Tilt down")),
    tool("plus", "Zoom in", () => change({ zoom: 1.25 })),
    tool("minus", "Zoom out", () => change({ zoom: 0.8 })),
    europeButton, worldButton,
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
      if (span > 0) {
        const [a, b] = pointers.values();
        const box = chart.getBoundingClientRect();
        change({ zoom: spacing() / span, anchor: { x: (a.x + b.x) / 2 - box.left, y: (a.y + b.y) / 2 - box.top } });
      }
      else if (isCube && perspective !== "top") change({ yaw: deltaX * 0.006, pitch: deltaY * 0.006 });
      else change({ panX: deltaX, panY: deltaY });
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
    if (event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? chart.clientHeight : 1;
    change({ zoom: Math.exp(clamp(-event.deltaY * unit * 0.002, -0.5, 0.5)),
      anchor: { x: event.offsetX, y: event.offsetY } });
  }, { passive: false });
  chart.addEventListener("blur", hideTip);
  chart.addEventListener("keydown", (event) => {
    const rotatable = isCube && perspective !== "top";
    const navigable = perspective === "top" ? [...places.values()] : groups;
    const changes = {
      ArrowLeft: rotatable ? { yaw: -15 * DEG } : { panX: 36 },
      ArrowRight: rotatable ? { yaw: 15 * DEG } : { panX: -36 },
      ArrowUp: rotatable ? { pitch: 8 * DEG } : { panY: 36 },
      ArrowDown: rotatable ? { pitch: -8 * DEG } : { panY: -36 },
      "+": { zoom: 1.25 }, "=": { zoom: 1.25 }, "-": { zoom: 0.8 },
    };
    if (Object.hasOwn(changes, event.key)) change(changes[event.key]);
    else if (event.key === "Home") fit();
    else if ((event.key === "PageDown" || event.key === "PageUp") && navigable.length) {
      keyboardIndex = keyboardIndex < 0 ? (event.key === "PageDown" ? 0 : navigable.length - 1)
        : (keyboardIndex + (event.key === "PageDown" ? 1 : -1) + navigable.length) % navigable.length;
      const group = navigable[keyboardIndex];
      const mark = screen.find((entry) => entry.group === group);
      showTip(group, null, mark?.top.x ?? 10, mark?.top.y ?? 50);
      status.textContent = markLabel(group);
    } else if (event.key === "Enter" && keyboardIndex >= 0) openGroup(navigable[keyboardIndex], null, chart);
    else if (event.key === "Escape" && !tooltip.hidden) hideTip();
    else return;
    event.preventDefault();
  });

  const missing = () => ctx.openFocus({
    ids: [...result.ids].filter((id) => !plottable.has(id)),
    label: isCube ? "Objects outside the cube" : "Objects outside the map",
  });
  const coverage = h("p", { class: "wg-coverage", text: `${num(shown.size)} of ${objectCount(result.ids.size)} shown` });
  const activeCollections = [...result.parts.keys()].map(collectionName);
  const scopeName = ctx.searchScope ? "Search results" : activeCollections.length <= 2
    ? activeCollections.join(" and ") || "No collections selected"
    : `${num(activeCollections.length)} collections`;
  const scope = h("div", { class: "wg-scope" },
    h("strong", { text: scopeName, title: !ctx.searchScope && activeCollections.length > 2
      ? activeCollections.join(", ") : null }), coverage);
  const activeRoleLabel = placeRole === "all" ? "All explicit roles" : roleName(placeRole);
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
  const proposalLabel = "Place proposals with unknown roles";
  const toggleProposals = () => ctx.changeGeographyOptions({ unknownPlaceProposals: !options.unknownPlaceProposals });
  const proposalToggle = proposals.size > 0 && h("label", { class: "wg-proposals-toggle" },
    h("input", { type: "checkbox", checked: options.unknownPlaceProposals, onchange: toggleProposals }), proposalLabel);
  const yearField = (label, value) => h("input", { type: "number", step: 1, "aria-label": label, value: value ?? "" });
  const fromYear = yearField("First year", requested.from ?? requested.searchFrom);
  const toYear = yearField("Last year", requested.to ?? requested.searchTo);
  const dateFilter = isCube && (fullDomain || options.from != null || options.to != null) &&
    h("form", { class: "wg-date-filter", onsubmit: event => {
      event.preventDefault();
      const readYear = input => Number.isSafeInteger(input.valueAsNumber) ? input.valueAsNumber : null;
      let cubeFrom = readYear(fromYear), cubeTo = readYear(toYear);
      if (cubeFrom != null && cubeTo != null && cubeFrom > cubeTo) [cubeFrom, cubeTo] = [cubeTo, cubeFrom];
      ctx.changeGeographyOptions({ cubeFrom, cubeTo });
    } },
    h("label", {}, "First year", fromYear),
    h("label", {}, "Last year", toYear),
    h("button", { type: "submit", text: "Apply years" }),
    manualYears && button("Reset years", resetYears));
  const excluded = result.ids.size - plottable.size;
  const noPlace = [...result.ids].filter(id => !known.has(id) && !(options.unknownPlaceProposals && proposals.has(id))).length;
  const noTime = result.ids.size - noPlace - dated.size;
  const outsideYears = dated.size - plottable.size;
  const reasons = [
    noPlace > 0 && `${objectCount(noPlace)} without an eligible place`,
    isCube && noTime > 0 && `${objectCount(noTime)} without an eligible date`,
    isCube && outsideYears > 0 && `${objectCount(outsideYears)} outside the selected years`,
  ].filter(Boolean);
  const toolsBody = legend.querySelector(".wg-legend-content");
  toolsBody.append(...[proposalToggle,
    reasons.length > 0 && h("ul", { class: "wg-exclusions" }, reasons.map(text => h("li", { text }))),
    excluded > 0 && groups.length > 0 && button("Unplotted objects", missing),
  ].filter(Boolean));
  legend.querySelector("summary").textContent = "Options";
  const activeYears = isCube && (options.from != null || options.to != null);
  const rangeLabel = options.from == null ? `Through ${options.to}` : options.to == null
    ? `From ${options.from}` : options.from > options.to ? "No overlapping years" : years(options.from, options.to);
  const yearControls = isCube && dateFilter && h("details", { class: "wg-years" },
    h("summary", { text: activeYears ? `Year filter: ${rangeLabel}` : "Years" }),
    h("div", { class: "wg-legend-content" }, dateFilter));
  const layerControls = isCube && availableByCollection.size > 1 && h("fieldset", { class: "wg-layers" },
    h("legend", { class: "visually-hidden", text: "Visible collections" }),
    [...availableByCollection].sort(([a], [b]) => collectionName(a).localeCompare(collectionName(b))).map(([id, ids]) =>
      h("label", {},
        h("input", { type: "checkbox", checked: !hidden.has(id), "data-cube-layer": id, onchange: event => {
          if (event.currentTarget.checked) hidden.delete(id);
          else hidden.add(id);
          ctx.changeGeographyOptions({ hiddenCubeCollections: [...hidden], geographyControl: id });
        } }),
        swatch(id), h("span", { text: collectionName(id) }), h("span", { class: "wg-layer-count", text: num(ids.size) }))));
  const fixedRole = result.parts.size > 0 && h("p", { class: "wg-role", text: `Place role: ${activeRoleLabel}` });
  const unknownLayer = options.unknownPlaceProposals && proposals.size > 0;
  const proposalKey = unknownLayer ? "Place proposals · role unknown"
    : work.includeProposed && groups.length > 0 ? "Proposed evidence" : null;
  const summary = h("div", { class: "wg-summary" }, scope, isCube && cubeFloorControl(ctx, "places"), roleSelector || fixedRole,
    yearControls,
    proposalKey && h("span", { class: "wg-proposals-active" },
      h("span", { class: "wg-proposal-key", "aria-hidden": "true" }), proposalKey),
    h("div", { class: "wg-summary-tools" }, ctx.searchBackLink, legend), layerControls);
  const stage = h("section", { class: "wg-stage", "aria-label": name }, summary, status, focus);
  const hasPlot = groups.length > 0;
  if (hasPlot) {
    chart.append(canvas, tooltip);
    const axis = isCube && domain && h("aside", { class: "wg-time-axis", "aria-label": "Catalogue dates" },
      h("span", { class: "wg-time-title", text: "Catalogue years" }),
      h("ol", {}, ticksFor(domain).reverse().map(year => {
        const [first, last] = domain;
        const position = first === last ? 50 : 100 * (last - year) / (last - first);
        const tick = h("li", { text: String(year) });
        tick.style.setProperty("--wg-year-fraction", `${position}%`);
        axisLabels.set(year, tick);
        return tick;
      })));
    stage.append(h("div", { class: "wg-plot" }, chart, axis, offscreen), cameraTools, fitButton, groupList);
  } else {
    const unassigned = proposals.size;
    const emptyText = isCube && plottable.size ? "Select a collection to show its objects."
      : isCube && dated.size ? "No objects fall within the selected years."
      : !result.ids.size ? ctx.searchScope ? "No objects match this search."
      : "Choose collections to see their objects here." : unassigned && !options.unknownPlaceProposals
      ? `Place proposals for ${objectCount(unassigned)} have no assigned place role. Plotting requires an explicit place role.` : isCube
      ? "No objects have eligible coordinates and a finite dating range for this view."
      : "No objects have eligible coordinates for the selected place role.";
    stage.append(h("div", { class: "wg-empty" },
      h("p", { text: emptyText }),
      result.ids.size > 0 && !isCube && button("Open cube", ctx.showCube),
      unassigned > 0 && !options.unknownPlaceProposals && button("Show place proposals", toggleProposals),
      result.ids.size ? button("View objects", missing)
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
  updatePerspective();
  updateExtentButtons();
  if (options.control) {
    [...stage.querySelectorAll("[data-cube-layer]")].find(input => input.dataset.cubeLayer === options.control)
      ?.focus({ preventScroll: true });
  }
  const saved = ctx.focus;
  if (saved?.groupKey || saved?.placeId) {
    const group = groups.find((candidate) => candidate.key === saved.groupKey)
      ?? [...places.values()].find(candidate => candidate.key === saved.groupKey)
      ?? places.get(saved.placeId);
    const part = group?.parts.get(saved.collectionId);
    if (group && (!saved.collectionId || part)) openGroup(group, part, chart, false, saved.ids);
  }
  const resize = new ResizeObserver(redraw);
  if (hasPlot) {
    resize.observe(chart);
    updateOffscreen();
    redraw();
    loadRegionBasemap();
  }
  return () => {
    resize.disconnect();
    cancelAnimationFrame(frameId);
  };
}
