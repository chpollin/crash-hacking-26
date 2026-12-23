import { dateRoles, originName, placeRoleName, placeRoles, roleLabel, UNCHECKED, UNEXPLAINED_PLACE, yearText } from "./labels.js";
import { fitCanvas, fold, h, num, token, years } from "../shared/dom.js";
import { bookmarkButton } from "./bookmark.js";
import { imagePlaceholder, proposalMethods, recordPreview } from "./record-detail.js";
import { HOME_WINDOW } from "../shared/state.js";
import { createProjection, outsideDirection } from "../geo/projection.js";
import { clamp, CUBE_CAMERA, DEG, getBasemap, paintGeographyFrame, pickGeographyMark, START_CAMERA, ticksFor, windowFor }
  from "./geography-canvas.js";
import { resolveGeographyOptions } from "./geography-options.js";
import { button, cameraControls, placeLegend, tool } from "./geography-controls.js";
import { addSourceLines } from "./geography-evidence.js";
import { cubeDecadeOverview, geographyGroups, placeRoleSegments, proposedPlaceEvidence, sharedPlaceRecords } from "./geography-model.js";
import { cubeFloorControl, renderCategoryCube } from "./category-cube.js";
import { createCubePreviews } from "./cube-previews.js";

const PAGE_SIZE = 24;
// Most places of the example lie here. A few distant ones would make Fit selection wider than Europe.
const CENTRAL_EUROPE = [5, 45, 20, 54.5];
const geographyRoleNames = { ...placeRoles, unknown: UNEXPLAINED_PLACE };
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

export function renderGeography(ctx) {
  const { container, catalog, index, result, work, view, signal, eventLayer } = ctx;
  const isCube = view === "cube";
  const requested = ctx.geographyOptions ?? {};
  if (!eventLayer && isCube && requested.floor === "types") return renderCategoryCube(ctx);
  const { options, pinnedRole, fixedRole } = resolveGeographyOptions(work, result, requested);
  const { roles, includeProposed } = options;
  const manualYears = requested.from != null || requested.to != null;
  const resetYears = () => ctx.changeGeographyOptions({ cubeFrom: null, cubeTo: null });
  const { groups, shown, plottable, availableByCollection, availableByPlace, groupCollections, domain, fullDomain, known, proposals, dated, availableRoles, recordedUnknown, proposedUnknown } =
    eventLayer ? {
      groups: eventLayer.events, domain: eventLayer.domain,
      shown: new Set(), plottable: new Set(), known: new Set(), proposals: new Set(), dated: new Set(),
      availableRoles: new Set(), availableByCollection: new Map(), availableByPlace: new Map(), groupCollections: new Map(),
    } : geographyGroups(index, work, result, isCube, options);
  if (isCube && requested.floor === "auto" && result.ids.size && !plottable.size &&
    !availableRoles.size && !proposals.size) {
    return renderCategoryCube({
      ...ctx,
      changeGeographyOptions: options => ctx.changeGeographyOptions({ cubeFloor: "types", ...options }),
    });
  }
  const hidden = new Set(options.hiddenCollections ?? []);
  const name = isCube ? "Space-time cube" : "Map";
  const collections = new Map(catalog.collections.map((entry) => [entry.id, entry]));
  const collectionName = (id) => collections.get(id)?.name ?? id;
  const color = role => token(Object.hasOwn(geographyRoleNames, role) ? `--place-role-${role}` : "--ink");
  const swatch = (role) => {
    const el = h("span", { class: "wg-swatch", "aria-hidden": "true" });
    el.style.backgroundColor = color(role);
    return el;
  };
  const chart = h("div", { class: "wg-scene", tabindex: 0, role: "group", "aria-label":
    `${name}. Use Page Up and Page Down to move between groups, Enter to open a group, arrow keys to ${isCube ? "rotate" : "pan"}, plus and minus to zoom.` });
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tooltip = h("div", { class: "wg-tooltip", id: "wg-tooltip", role: "tooltip", hidden: true });
  const previews = isCube && !eventLayer ? createCubePreviews({ index, loadDetail: ctx.loadDetail, signal }) : null;
  const focus = h("section", { class: "wg-focus", "aria-labelledby": "wg-focus-title", hidden: true });
  const status = h("div", { class: "visually-hidden", role: "status" });
  const defaultCamera = isCube ? CUBE_CAMERA : START_CAMERA;
  const savedCamera = options.camera;
  const camera = { ...defaultCamera, ...savedCamera?.angles };
  const startingWindow = eventLayer?.window ?? work.window ?? (ctx.example && !isCube ? CENTRAL_EUROPE : HOME_WINDOW);
  let projection = createProjection(savedCamera?.window ?? startingWindow);
  const projected = groups.map(group => ({
    group, parts: [...(group.parts?.values() ?? [])].sort(collectionOrder).map(part => {
      part.roleSegments = placeRoleSegments(part, index, isCube);
      return part;
    }),
    slots: [...(groupCollections.get(group.key) ?? [])].sort((a, b) => a.localeCompare(b)),
  }));
  const placeKey = group => group.placeId;
  const spatial = new Map();
  for (const entry of projected) {
    const { lon, lat } = entry.group;
    const placeId = placeKey(entry.group);
    if (!spatial.has(placeId)) spatial.set(placeId, { placeId, lon, lat, entries: [] });
    spatial.get(placeId).entries.push(entry);
  }
  const places = eventLayer?.byPlace ?? new Map();
  for (const group of eventLayer ? [] : groups) {
    const key = placeKey(group);
    if (!isCube) {
      places.set(key, group);
      continue;
    }
    let place = places.get(key);
    if (!place) {
      place = { key: JSON.stringify([group.placeId]), placeId: group.placeId,
        unknownProposal: group.unknownProposal, label: group.label,
        parts: new Map(), ids: new Set(), explicitIds: new Set(), start: null, end: null };
      places.set(key, place);
    }
    place.unknownProposal &&= group.unknownProposal;
    for (const id of group.explicitIds) place.explicitIds.add(id);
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
  if (isCube && !eventLayer) {
    for (const place of places.values()) {
      for (const part of place.parts.values()) part.roleSegments = placeRoleSegments(part, index, true);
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
  const maxTotal = groups.reduce((max, group) => Math.max(max, group.ids?.size ?? 0), 1);
  const overview = isCube && !eventLayer && groups.length >= 250 ? cubeDecadeOverview(spatial, index) : null;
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
  const usesDecades = () => Boolean(overview && perspective !== "top" && camera.zoom < 1.8);
  const visibleGroups = () => usesDecades() ? overview.groups : groups;
  let ruledPlace = null;
  let tipGroup = null;
  let tipPart = null;
  let tipRole = null;
  let tipProposal = null;
  let tipX = 0;
  let tipY = 0;
  let listDirection = "";
  let listRegion;
  let basemapLoad;
  const axisLabels = new Map();
  const offscreen = h("div", { class: "wg-offscreen", role: "group", "aria-label": "Places beyond the map region" });

  function groupName(group) {
    if (eventLayer) return group.event ?? group.label;
    return `${group.label}${spanText(group)}`;
  }

  function markLabel(group, part = null) {
    if (eventLayer) return group.event ? `${group.event}, ${group.place}, ${group.date} ${eventLayer.year}`
      : `${group.label}, ${group.events.length} ${group.events.length === 1 ? "event" : "events"}`;
    const subset = part ? [part] : [...group.parts.values()].sort(collectionOrder);
    return `${groupName(group)}, ${objectCount(part?.ids.size ?? group.ids.size)}. ${subset.map(({ collectionId, ids }) =>
      `${collectionName(collectionId)} (${num(ids.size)})`).join(", ")}`;
  }

  function setupFrame() {
    frameId = null;
    const { ctx: paint, w, ht } = fitCanvas(canvas);
    if (!paint || !w || !ht) return;
    const moving = isCube && dragged && pointers.size > 0 && projected.length > 1000;
    const topView = isCube && perspective === "top";
    const decades = usesDecades();
    const resolution = decades ? "decades" : "catalogue";
    if (previews && chart.dataset.timeResolution !== resolution) {
      chart.dataset.timeResolution = resolution;
      if (overview) axis.querySelector(".wg-time-title").textContent = decades ? "Catalogue years by decade" : "Catalogue years";
    }
    const activePlace = !eventLayer && topView && focused ? places.get(placeKey(focused.group)) : null;
    const highlight = activePlace ? { ...focused, group: activePlace, part: activePlace.parts.get(focused.part?.collectionId) } : focused;
    screen = paintGeographyFrame(paint, {
      w, ht, projection, camera, isCube, domain, basemap, moving, spatial: decades ? overview.spatial : spatial, places,
      maxTotal: topView ? maxPlaceTotal : maxTotal, focused: highlight, color, topView, clipGeography: true,
      connectionOverlay: focus.hidden ? null : connectionOverlay, ruledPlace,
      eventLayer,
      timeAxis: ticks => {
        let next = ht - 12;
        const step = 18;
        for (const [i, { year, x, y }] of ticks.entries()) {
          const label = axisLabels.get(year);
          if (!label) continue;
          const top = clamp(y, 40 + (ticks.length - i - 1) * step, next);
          label.style.setProperty("--wg-axis-x", `${clamp(x - 9, 43, w - 4)}px`);
          label.style.setProperty("--wg-axis-y", `${top}px`);
          next = top - step;
        }
      },
    });
    previews?.update(screen, { w, ht, zoom: camera.zoom, moving: pointers.size > 0 || topView });
  }

  /** The years stand at the column one points at, because a scale at the edge of a tilted cube is read wrongly. */
  function rule(placeId = null) {
    if (!isCube || eventLayer || ruledPlace === placeId) return;
    ruledPlace = placeId;
    redraw();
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
    tipRole = tipProposal = null;
    canvas.classList.remove("wg-pointing");
    chart.removeAttribute("aria-describedby");
  }

  function showTip(group, part, x, y, { role = null, proposed = null, roleCount = null, segment = null } = {}) {
    tipX = x;
    tipY = y;
    if (tipGroup !== group || tipPart !== part || tipRole !== role || tipProposal !== proposed) {
      tipGroup = group;
      tipPart = part;
      tipRole = role;
      tipProposal = proposed;
      if (eventLayer) tooltip.replaceChildren(h("strong", { text: markLabel(group) }));
      else if (previews) {
        const ids = segment?.ids ?? part?.ids ?? group.ids;
        const period = group.start == null ? "" : `, ${group.decade ? "decade " : ""}${years(group.start, group.end)}`;
        tooltip.replaceChildren(h("strong", { text: group.label + period }),
          h("span", { text: objectCount(ids.size) }), previews.hover(ids, positionTip));
      } else {
        const matchingParts = part ? [part] : [...group.parts.values()];
        const roles = new Set(matchingParts.flatMap(entry => entry.roleSegments.map(segment => segment.role)));
        tooltip.replaceChildren(
        h("strong", { text: group.label }),
        group.start != null && h("span", { text: `Catalogue ${group.start === group.end ? "year" : "interval"} ${years(group.start, group.end)}` }),
        h("span", { text: part
          ? `${objectCount(roleCount ?? part.ids.size)}, ${collectionName(part.collectionId)}`
          : objectCount(group.ids.size) }),
        h("span", { text: role ? geographyRoleNames[role]
          : [...roles].map(value => geographyRoleNames[value] ?? value).join(", ") }),
        (proposed ?? matchingParts.some(entry => entry.proposed)) && h("span", { text: UNCHECKED }),
        );
      }
    }
    tooltip.hidden = false;
    positionTip();
    chart.setAttribute("aria-describedby", "wg-tooltip");
  }

  function positionTip() {
    if (tooltip.hidden) return;
    tooltip.style.left = `${clamp(tipX + 10, 4, Math.max(4, chart.clientWidth - tooltip.offsetWidth - 4))}px`;
    const above = tipY - tooltip.offsetHeight - 8;
    tooltip.style.top = `${clamp(above >= 4 ? above : tipY + 12, 4, Math.max(4, chart.clientHeight - tooltip.offsetHeight - 4))}px`;
  }

  function closeFocus() {
    focus.hidden = true;
    groupList.hidden = false;
    focused = null;
    connectionOverlay = null;
    if (eventLayer) {
      ctx.onStation(null);
      stationPicker.value = "";
    }
    else ctx.setFocus(null);
    const restore = opener?.isConnected ? opener : chart;
    restore.focus({ preventScroll: !eventLayer });
    redraw();
  }

  function openGroup(group, part, trigger, moveFocus = true, savedIds = null, segment = null) {
    if (eventLayer) {
      const event = group.event ? group : group.events.find(candidate => candidate === focused?.group) ?? group.events[0];
      if (moveFocus && directionOf(event)) {
        const { lon, lat } = event;
        changeWindow([lon - 14, Math.max(-90, lat - 8), lon + 14, Math.min(90, lat + 8)]);
      }
      const close = tool("close", "Close", closeFocus);
      if (!focus.contains(trigger)) opener = trigger;
      focused = { group: event };
      if (moveFocus) ctx.onStation(event.id);
      hideTip();
      const siblings = places.get(event.placeId).events;
      focus.replaceChildren(
        h("div", { class: "wg-focus-head" }, h("h2", { id: "wg-focus-title", text: event.event }), close),
        ...eventLayer.detail(event).filter(Boolean),
        ...(siblings.length > 1 ? [h("div", { class: "wg-actions" },
          siblings.filter(candidate => candidate !== event).map(candidate =>
            button(candidate.event, action => openGroup(candidate, null, action.currentTarget))))] : []),
      );
      stationPicker.value = event.id;
      focus.hidden = false;
      if (moveFocus) close.focus();
      redraw();
      return;
    }
    const membership = segment?.ids ?? part?.ids ?? group.ids;
    const ids = savedIds ? savedIds.filter((id) => membership.has(id)) : [...membership];
    if (!ids.length) return;
    const point = spatial.get(placeKey(group));
    if (moveFocus && point && directionOf(point)) {
      const { lon, lat } = point;
      changeWindow([lon - 14, Math.max(-90, lat - 8), lon + 14, Math.min(90, lat + 8)]);
    }
    const selection = { ids, label: groupName(group), groupKey: group.key, placeId: group.placeId,
      collectionId: part?.collectionId, view,
      ...(segment && { segmentRole: segment.role, segmentProposed: segment.proposed }) };
    const close = tool("close", "Close", closeFocus);
    opener = trigger;
    focused = { group, part, segment };
    connectionOverlay = null;
    if (!savedIds) ctx.setFocus(selection);
    hideTip();
    const selectedIds = new Set(ids);
    const connections = segment?.role === "unknown" ? null : placeConnections(group, selectedIds);
    const parts = (part ? [part] : [...group.parts.values()].sort(collectionOrder)).map((entry) => ({
      ...entry,
      ids: part ? selectedIds : savedIds ? new Set([...entry.ids].filter((id) => selectedIds.has(id))) : entry.ids,
    })).filter((entry) => entry.ids.size > 0);
    const claims = parts.flatMap((entry) => entry.claims).filter((claim) => selectedIds.has(claim.id)
      && (!segment || ((claim.unknownProposal ? "unknown" : claim.role) === segment.role
        && proposedPlaceEvidence(claim, index, isCube) === segment.proposed)));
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
      h("li", {}, h("span", { text: collectionName(entry.collectionId) }),
        h("strong", { text: num(entry.ids.size) }))));
    const actions = h("div", { class: "wg-actions" },
      button("View objects", () => ctx.openFocus(selection)),
      bookmarkButton({ ...ctx, ids, onChange: saved => {
        status.textContent = `${objectCount(ids.length)} ${saved ? "saved" : "removed from saved"}`;
      } }),
      (part || (isCube && group.key !== places.get(placeKey(group)).key)) &&
        button(`All objects in ${group.label}`, () => openGroup(places.get(placeKey(group)), null, opener)));
    focus.replaceChildren(
      h("div", { class: "wg-focus-head" }, h("h2", { id: "wg-focus-title", text: selection.label }), close),
      actions,
      h("p", { text: objectCount(ids.length) }), breakdown,
      h("p", { class: "wg-source-summary", text: group.unknownProposal ? UNEXPLAINED_PLACE : sourceSummary }),
      h("details", {}, h("summary", { text: isCube ? "Place and date evidence" : "Place evidence" }), details),
      groupRecords(selection),
      ...(connections ? [connections] : []),
    );
    focus.hidden = false;
    if (groupList.open) groupList.hidden = true;
    if (moveFocus) close.focus({ preventScroll: true });
    redraw();
  }

  async function loadRecordPreview(slot, row, showEvidence) {
    let detail;
    let preview;
    try {
      detail = await ctx.loadDetail(row);
      if (detail) preview = recordPreview(detail, { ...row, collectionName: collectionName(row.collectionId) });
    } catch {
      preview = imagePlaceholder("Preview unavailable.");
    }
    if (signal?.aborted || !slot.isConnected) return;
    slot.replaceChildren(preview || imagePlaceholder());
    slot.hidden = false;
    if (detail) showEvidence?.(detail);
  }

  function groupRecords(selection) {
    const list = h("ol", { class: "wg-record-list", "aria-label": "Selected objects" });
    const more = button("Show more objects", appendPage);
    let offset = 0;
    function appendPage() {
      for (const id of selection.ids.slice(offset, offset + PAGE_SIZE)) {
        const row = index.objects.get(id);
        const title = row.title || "Untitled object";
        const preview = h("div", { class: "wg-record-preview", text: "Loading preview…" });
        const open = button(title, () => ctx.openFocus({ ...selection, ids: [id], recordId: id }));
        list.append(h("li", { "data-record-id": id }, h("div", {}, open, h("small", { text: yearText(row.time) })), preview));
        loadRecordPreview(preview, row);
      }
      offset += PAGE_SIZE;
      more.hidden = offset >= selection.ids.length;
    }
    appendPage();
    return h("div", {}, list, more);
  }

  function placeConnections(group, ids) {
    const connections = sharedPlaceRecords(group, ids, places.values());
    if (!connections.length) return null;
    const rows = connections.map(({ place, ids }) => {
      const label = `${group.label} and ${place.label}`;
      return h("li", {}, button(`${place.label}, ${objectCount(ids.length)}`,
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
    const role = group.unknownProposal ? UNEXPLAINED_PLACE : [...new Set(claims.map(claim => placeRoleName(claim.role)))].join(", ");
    const provenance = [...new Set(claims.map(claim => originName(claim.origin)))].join(", ");
    const imageSlot = h("div", { class: "wg-single-preview", hidden: true });
    const bookmark = bookmarkButton({ ...ctx, ids: [row.id],
      onChange: saved => { status.textContent = saved ? "Saved" : "Removed from saved"; } });
    const entire = places.get(placeKey(group));
    const evidence = h("p", { class: "wg-source-summary", text: `${role}. ${group.unknownProposal ? UNCHECKED : provenance}` });
    const methods = [...new Set(claims.flatMap(proposalMethods))];
    focus.replaceChildren(
      h("div", { class: "wg-focus-head" }, h("h2", { id: "wg-focus-title", text: row.title || "Untitled object" }), close),
      h("p", { text: institution }),
      h("p", { text: `${group.label}, ${yearText(row.time)}` }),
      evidence,
      ...(methods.length ? [h("ul", { class: "ws-claim-list" }, methods.map(text => h("li", { text })))] : []),
      imageSlot,
      h("div", { class: "wg-actions" },
        button("View object", () => ctx.openFocus({ ...selection, recordId: row.id })), bookmark,
        (part || group.key !== entire.key) && entire.ids.size > 1
          && button(`All objects in ${group.label}`, () => openGroup(entire, null, opener))),
      ...(connections ? [connections] : []),
    );
    loadRecordPreview(imageSlot, row, detail => {
      const references = new Set(claims.map(claim => claim.ref).filter(Boolean));
      const wording = [...new Set((detail.places ?? [])
        .filter(claim => references.has(claim.ref) && claim.value)
        .map(claim => claim.value))];
      if (wording.length) evidence.append(h("span", { class: "wg-place-wording", text: wording.join(", ") }));
    });
  }

  const legend = h("details", { class: "wg-legend" },
    h("summary", { text: "Legend" }),
    h("div", { class: "wg-legend-content" },
      h("p", { text: eventLayer ? isCube
        ? "Dots mark recorded dates. Capped lines show possible date ranges. Dotted links show the order of places."
        : "Dotted links show the recorded order of places."
        : isCube ? "Dot size shows the object count. In dense views, nearby years at one place are grouped by decade. Zoom in for catalogue dates and image previews. Lines show catalogue date ranges. Arrows mark ranges extending beyond the selected years." : "Circle area shows object count per place. Small counts have a minimum visible size." }),
      !eventLayer && !isCube && h("p", { text: "Counts include places outside the current view. All places brings them into view." }),
      !eventLayer && h("ul", { class: "wg-breakdown", role: "list" }, [...counts].sort(([a], [b]) => collectionName(a).localeCompare(collectionName(b)))
        .map(([id, ids]) => h("li", {}, h("span", { text: collectionName(id) }), h("strong", { text: num(ids.size) })))),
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
  // On a narrow screen one button stands for the arrows, which would cover the drawing.
  const outside = button("", event => openPlaceList(event.currentTarget, "any"));
  outside.className = "wg-outside";
  const listScope = h("p", { class: "wg-list-scope", hidden: true });
  const listTitle = () => `Points as a list (${num(visibleGroups().length)})`;
  let listTrigger;
  const groupList = h("details", { class: isCube ? "wg-list" : "wg-list wg-map-search" },
    h("summary", { text: isCube ? listTitle() : "Close place search" }),
    listScope,
    directionFilter, groupSearch, groupRows, groupPager);

  function openPlaceList(trigger, direction = "") {
    listTrigger = trigger;
    listDirection = direction;
    listRegion = projection.win;
    listPage = 0;
    groupSearch.value = "";
    groupList.hidden = false;
    groupList.open = true;
    renderGroupList(false);
    groupSearch.focus();
  }

  function directionOf(place, window = projection.win) {
    const center = (window[0] + window[2]) / 2;
    const lon = place.lon + 360 * Math.round((center - place.lon) / 360);
    return outsideDirection(window, lon, place.lat);
  }

  function updateOffscreen() {
    if (eventLayer) {
      offscreen.hidden = outside.hidden = true;
      return;
    }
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
      const amount = `${num(count)} ${count === 1 ? "place" : "places"}`;
      const description = `${label}, outside the picture: ${amount}, ${objectCount(marker.ids.size)}. Opens a list.`;
      return h("button", { class: `wg-offscreen-${direction.toLowerCase()}`, "aria-label": description, "data-tip": description,
        type: "button", text: `${arrow} ${num(count)} more ${count === 1 ? "place" : "places"}`, onclick: event => openPlaceList(event.currentTarget, direction) });
    }));
    offscreen.hidden = outside.hidden = !offscreen.childElementCount;
    const total = [...markers.values()].reduce((sum, marker) => sum + marker.places.size, 0);
    outside.textContent = `${num(total)} ${total === 1 ? "place" : "places"} outside the picture`;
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
    const query = fold(groupSearch.value.trim());
    directionFilter.hidden = listScope.hidden = !listDirection;
    if (listDirection) listScope.textContent = `Outside the picture${listDirection === "any" ? "" : `, ${directions[listDirection][1].toLowerCase()}`}`;
    const matches = visibleGroups().filter(group => (!listDirection || (listDirection === "any" ? directionOf(group, listRegion) : directionOf(group, listRegion) === listDirection))
      && (!query || fold(groupName(group)).includes(query)));
    const rows = matches.slice(start, start + PAGE_SIZE).map((group) => {
      const row = button(`${groupName(group)}, ${objectCount(group.ids.size)}`, (event) => openGroup(group, null, event.currentTarget));
      row.dataset.tip = markLabel(group);
      const parts = [...group.parts.values()].sort(collectionOrder);
      return h("li", {}, row, h("div", { class: "wg-segments" }, parts.map((part) => {
        const segment = button(`${collectionName(part.collectionId)} (${num(part.ids.size)})`,
          (event) => openGroup(group, part, event.currentTarget));
        segment.dataset.tip = markLabel(group, part);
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
    if (!eventLayer && !isCube && !groupList.open && listTrigger) {
      (listTrigger.isConnected ? listTrigger : chart).focus();
    }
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
    const wasDecades = usesDecades();
    camera.zoom = nextZoom;
    if (wasDecades !== usesDecades()) refreshGroupNavigation();
    camera.panX += panX;
    camera.panY += panY;
    rememberCamera();
    hideTip();
    redraw();
  }

  const fit = () => {
    changeWindow(eventLayer ? startingWindow : windowFor(groups, startingWindow));
  };
  const perspectiveAngles = {
    orbit: { yaw: CUBE_CAMERA.yaw, pitch: CUBE_CAMERA.pitch },
    top: { yaw: 0, pitch: 90 * DEG },
    time: { yaw: 0, pitch: 0 },
  };
  const perspectiveButtons = new Map();
  function refreshGroupNavigation() {
    keyboardIndex = -1;
    listPage = 0;
    if (!isCube || eventLayer) return;
    groupList.querySelector("summary").textContent = listTitle();
    if (groupList.open) renderGroupList(false);
    else groupRows.replaceChildren();
  }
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
    refreshGroupNavigation();
    hideTip();
    redraw();
  }
  const perspectives = isCube && h("div", { class: "wg-perspectives", role: "group", "aria-label": "Perspective" },
    [["orbit", "3D"], ["top", "From above"], ["time", "From the side"]].map(([view, label]) => {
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
  const fitButton = groups.length > 0 && button("All places", fit);
  const cameraTools = cameraControls({ isCube, perspectives, change, regions: [europeButton, worldButton, fitButton] });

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
    const mark = previews?.pick(event.offsetX, event.offsetY) ?? pickGeographyMark(screen, event.offsetX, event.offsetY);
    canvas.classList.toggle("wg-pointing", Boolean(mark));
    if (mark) showTip(mark.group, mark.part, event.offsetX, event.offsetY, mark);
    else hideTip();
    rule(mark?.group.placeId);
  });
  canvas.addEventListener("pointerup", (event) => {
    if (!pointers.delete(event.pointerId) || pointers.size) return;
    if (dragged) return redraw();
    const mark = previews?.pick(event.offsetX, event.offsetY) ?? pickGeographyMark(screen, event.offsetX, event.offsetY);
    if (mark) openGroup(mark.group, mark.part, chart, true, null, mark.segment);
  });
  canvas.addEventListener("pointercancel", (event) => {
    if (pointers.delete(event.pointerId) && !pointers.size) redraw();
  });
  canvas.addEventListener("pointerleave", () => { hideTip(); rule(null); });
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
    const navigable = eventLayer || perspective !== "top" ? visibleGroups() : [...places.values()];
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
      const mark = screen.find((entry) => entry.group === group || entry.group.events?.includes(group));
      showTip(group, null, mark?.top.x ?? 10, mark?.top.y ?? 50);
      status.textContent = markLabel(group);
    } else if (event.key === "Enter" && navigable[keyboardIndex]) openGroup(navigable[keyboardIndex], null, chart);
    else if (event.key === "Escape" && !tooltip.hidden) hideTip();
    else return;
    event.preventDefault();
  });

  const missing = () => ctx.openFocus({
    ids: [...result.ids].filter((id) => !plottable.has(id)),
    label: isCube ? "Objects outside the cube" : "Objects outside the map",
  });
  const excluded = result.ids.size - plottable.size;
  const noPlace = [...result.ids].filter(id => !known.has(id) && !(options.unknownPlaceProposals && proposals.has(id))).length;
  const noTime = result.ids.size - noPlace - dated.size;
  const outsideYears = dated.size - plottable.size;
  const needsYear = isCube || options.from != null || options.to != null;
  // Stated only where it is the whole reason, so neither with hidden collections nor with a year filter.
  const lacking = !eventLayer && shown.size > 0 && shown.size === plottable.size && (!needsYear || outsideYears === 0)
    ? [noPlace > 0 && "coordinates", needsYear && noTime > 0 && "a year"].filter(Boolean) : [];
  const coverage = h("p", { class: "wg-coverage", text: `${num(shown.size)} of ${objectCount(result.ids.size)} ${
    lacking.length ? `have ${lacking.join(" and ")}` : "shown"}` });
  const scopeName = ctx.selectionLabel || ctx.searchLabel || "No collections selected";
  const scope = h("div", { class: "wg-scope metadata-row" },
    h("strong", { text: eventLayer?.scope ?? scopeName }),
    eventLayer ? h("p", { class: "wg-coverage", text: `${eventLayer.year}, Regesta Imperii` }) : coverage,
    ctx.example && h("button", { type: "button", class: "text-btn", text: "Choose collections", onclick: () => ctx.showCollections() }));
  const { roleLegend, toggleProposals } = placeLegend({
    options, pinnedRole, fixedRole, availableRoles, proposals,
    hasSelection: result.ids.size > 0, change: ctx.changeGeographyOptions, swatch, isCube,
  });
  const yearField = (label, value) => h("input", { type: "number", step: 1, "aria-label": label, value: value ?? "" });
  const fromYear = yearField("First year", requested.from ?? requested.searchFrom);
  const toYear = yearField("Last year", requested.to ?? requested.searchTo);
  const dateFilter = !eventLayer && (fullDomain || options.from != null || options.to != null) &&
    h("form", { class: "wg-date-filter", onsubmit: event => {
      event.preventDefault();
      const readYear = input => Number.isSafeInteger(input.valueAsNumber) ? input.valueAsNumber : null;
      let cubeFrom = readYear(fromYear), cubeTo = readYear(toYear);
      if (cubeFrom != null && cubeTo != null && cubeFrom > cubeTo) [cubeFrom, cubeTo] = [cubeTo, cubeFrom];
      ctx.changeGeographyOptions({ cubeFrom, cubeTo });
    } },
    !isCube && h("p", { text: "Filter by the dates of catalogue objects. Undated objects appear when the year range is clear." }),
    h("label", {}, "First year", fromYear),
    h("label", {}, "Last year", toYear),
    h("button", { type: "submit", text: "Apply years" }),
    manualYears && button("Reset years", resetYears));
  const reasons = [
    recordedUnknown?.size > 0 && `${objectCount(recordedUnknown.size)} shown at a place mentioned without a reason`,
    proposedUnknown?.size > 0 && `${objectCount(proposedUnknown.size)} shown at a place mentioned without a reason, matched by this tool`,
    noPlace > 0 && `${objectCount(noPlace)} without coordinates`,
    needsYear && noTime > 0 && `${objectCount(noTime)} without a year`,
    outsideYears > 0 && `${objectCount(outsideYears)} outside the selected years`,
  ].filter(Boolean);
  const toolsBody = legend.querySelector(".wg-legend-content");
  if (!eventLayer) toolsBody.append(...[!fixedRole && h("label", { class: "wg-proposals-toggle" },
    h("input", { type: "checkbox", checked: includeProposed, onchange: () =>
      ctx.changeGeographyOptions({ geographyRoles: roles, geographyProposals: !includeProposed,
        unknownPlaceProposals: options.unknownPlaceProposals }) }), "Include roles and dates added by this tool"),
    !isCube && groups.length > 0 && button("Find a place", () => {
      legend.open = false;
      openPlaceList(legend.querySelector("summary"));
    }),
    reasons.length > 0 && h("ul", { class: "wg-exclusions" }, reasons.map(text => h("li", { text }))),
    excluded > 0 && groups.length > 0 && button("Unplotted objects", missing),
  ].filter(Boolean));
  legend.querySelector("summary").textContent = "Options";
  const activeYears = options.from != null || options.to != null;
  const rangeLabel = options.from == null ? `Through ${options.to}` : options.to == null
    ? `From ${options.from}` : options.from > options.to ? "No overlapping years" : years(options.from, options.to);
  const yearControls = dateFilter && h("details", { class: "wg-years" },
    h("summary", { text: activeYears ? `Year filter: ${rangeLabel}` : isCube ? "Years" : "Catalogue years" }),
    h("div", { class: "wg-legend-content" }, dateFilter));
  const layerControls = isCube && availableByCollection.size > 1 && h("fieldset", { class: "wg-layers" },
    h("legend", { class: "visually-hidden", text: "Visible collections" }),
    [...availableByCollection].sort(([a], [b]) => collectionName(a).localeCompare(collectionName(b))).map(([id, ids]) =>
      h("label", {},
        h("input", { type: "checkbox", checked: !hidden.has(id), "data-cube-layer": id, "data-geography-control": id, onchange: event => {
          if (event.currentTarget.checked) hidden.delete(id);
          else hidden.add(id);
          ctx.changeGeographyOptions({ hiddenCubeCollections: [...hidden], geographyControl: id });
        } }),
        h("span", { text: collectionName(id) }), h("span", { class: "wg-layer-count", text: num(ids.size) }))));
  const exit = eventLayer && h("a", { href: ctx.exitHref, text: ctx.exitLabel ?? "Exit itinerary", onclick: event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button > 0) return;
    event.preventDefault();
    ctx.onExit();
  } });
  const stationPicker = eventLayer && h("select", { "aria-label": "Station", onchange: event => {
    const group = groups.find(group => group.id === event.currentTarget.value);
    if (group) openGroup(group, null, event.currentTarget);
    else closeFocus();
  } }, h("option", { value: "", text: "Choose a station" }),
  groups.map(group => h("option", { value: group.id, text: `${group.place}: ${group.event}` })));
  const hasSelection = eventLayer || ctx.searchScope || Object.keys(work.collections ?? {}).length > 0 || result.ids.size > 0;
  const summary = hasSelection && h("div", { class: "wg-summary" }, scope, !eventLayer && isCube && cubeFloorControl(ctx, "places"),
    yearControls, stationPicker,
    h("div", { class: "wg-summary-tools metadata-row" }, ctx.searchBackLink, exit, legend), roleLegend, layerControls);
  if (ctx.searchScope && shown.size === 1 && groups.length === 1) {
    const evidence = [...groups[0].parts.values()].flatMap(part => part.claims).find(claim =>
      claim.producer?.startsWith("llm:") && claim.identity?.producer === "rule:gnd-unqualified-name" &&
      claim.identity.status === "proposed");
    if (evidence) summary.append(button(`${evidence.label}: proposal of a language model (LLM) and GND match`,
      event => openGroup(groups[0], null, event.currentTarget)));
  }
  const stage = h("section", { class: eventLayer ? "wg-stage wg-events" : "wg-stage", "aria-label": name }, summary, status, focus);
  const hasPlot = groups.length > 0;
  chart.append(canvas);
  if (previews) chart.append(previews.layer);
  chart.append(tooltip);
  const axis = isCube && domain && h("aside", { class: "wg-time-axis", "aria-label": eventLayer ? "Historical dates" : "Catalogue dates" },
      h("span", { class: "wg-time-title", text: eventLayer ? String(eventLayer.year) : "Catalogue years" }),
      h("ol", {}, [...(eventLayer?.ticks ?? ticksFor(domain))].reverse().map(year => {
        const tick = h("li", { text: eventLayer ? eventLayer.dayLabel(year) : String(year) });
        axisLabels.set(year, tick);
        return tick;
      })));
  stage.append(h("div", { class: "wg-plot" }, chart, axis, offscreen), cameraTools);
  if (hasPlot) {
    if (!eventLayer) stage.append(outside, groupList);
  }
  else {
    const unassigned = proposals.size;
    const emptyText = isCube && plottable.size ? "Select a collection to show its objects."
      : isCube && dated.size ? "No objects fall within the selected years."
      : !result.ids.size ? ctx.searchScope ? "No objects match this search."
      : "Choose collections to see their objects here." : unassigned && !options.unknownPlaceProposals
      ? `${objectCount(unassigned)} mention a place without giving a reason.` : isCube
      ? "None of these objects has a year and a place with coordinates."
      : "None of these objects has a place with coordinates in the selected role.";
    stage.append(h("div", { class: "wg-empty" },
      h("p", { text: emptyText }),
      result.ids.size > 0 && !isCube && button("Open cube", ctx.showCube),
      result.ids.size > 0 && isCube && !plottable.size && button("Group by object type", () => ctx.changeGeographyOptions({ cubeFloor: "types" })),
      unassigned > 0 && !options.unknownPlaceProposals && button("Show these places", toggleProposals),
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
  refreshGroupNavigation();
  updateExtentButtons();
  if (options.control) {
    [...stage.querySelectorAll("[data-geography-control]")].find(input => input.dataset.geographyControl === options.control)
      ?.focus({ preventScroll: true });
  }
  const saved = ctx.focus;
  if (eventLayer) {
    const station = ctx.station === undefined ? eventLayer.defaultStation : ctx.station;
    const event = groups.find(group => group.id === station);
    if (event) openGroup(event, null, chart, false);
  } else if (saved?.groupKey || saved?.placeId) {
    const group = groups.find((candidate) => candidate.key === saved.groupKey)
      ?? overview?.groups.find(candidate => candidate.key === saved.groupKey)
      ?? [...places.values()].find(candidate => candidate.key === saved.groupKey)
      ?? places.get(saved.placeId);
    const part = group?.parts.get(saved.collectionId);
    const segment = part?.roleSegments.find(candidate =>
      candidate.role === saved.segmentRole && candidate.proposed === saved.segmentProposed);
    if (group && (!saved.collectionId || part) && (!saved.segmentRole || segment)) {
      openGroup(group, part, chart, false, saved.ids, segment);
    }
  }
  const resize = new ResizeObserver(redraw);
  resize.observe(chart);
  updateOffscreen();
  redraw();
  loadRegionBasemap();
  return () => {
    resize.disconnect();
    cancelAnimationFrame(frameId);
  };
}
