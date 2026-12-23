import { token } from "../shared/dom.js";
import { HOME_WINDOW } from "../shared/state.js";

export const DEG = Math.PI / 180;
export const START_CAMERA = { yaw: 0, pitch: 90 * DEG, zoom: 1, panX: 0, panY: 0 };
export const CUBE_CAMERA = { ...START_CAMERA, yaw: -18 * DEG, pitch: 22 * DEG };
export const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

const DOT_FILL = 0.3;
// Few dots hardly cover each other. Translucent they would only lose the colour of their role.
const CLOUD = 100;

const basemapRequests = new Map();
export function getBasemap(world = false) {
  const file = world ? "basemap-world.json" : "basemap.json";
  if (!basemapRequests.has(file)) basemapRequests.set(file, fetch(new URL(`../assets/${file}`, import.meta.url)).then((response) => {
    if (!response.ok) throw new Error("Basemap unavailable");
    return response.json();
  }).then(data => ({ layers: basemapPaths(data), bounds: world ? [-180, -90, 180, 90] : HOME_WINDOW })).catch(() => null));
  return basemapRequests.get(file);
}

export function windowFor(groups, fallback) {
  if (!groups.length) return fallback;
  const longitude = [...new Set(groups.map(({ lon }) => lon))].sort((a, b) => a - b);
  let gap = longitude[0] + 360 - longitude.at(-1), gapIndex = longitude.length - 1;
  for (let i = 0; i < longitude.length - 1; i += 1) {
    const distance = longitude[i + 1] - longitude[i];
    if (distance > gap) {
      gap = distance;
      gapIndex = i;
    }
  }
  const west = longitude[(gapIndex + 1) % longitude.length];
  const east = west + 360 - gap;
  let south = 90, north = -90;
  for (const { lat } of groups) {
    south = Math.min(south, lat);
    north = Math.max(north, lat);
  }
  const ew = Math.min(gap / 2, Math.max(0.35, (east - west) * 0.19));
  const ns = Math.max(0.26, (north - south) * 0.19);
  return [west - ew, Math.max(-90, south - ns), east + ew, Math.min(90, north + ns)];
}

function cameraPoint({ yaw, pitch }) {
  const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
  return (x, y, z) => ({
    x: x * cy + z * sy,
    y: -(y * cp + (-x * sy + z * cy) * sp),
    depth: (-x * sy + z * cy) * cp - y * sp,
  });
}

function projectedBounds(projection, point, highest) {
  const bounds = projection.floor.flatMap(([x, z]) => [point(x, 0, z), point(x, highest, z)]);
  return {
    left: Math.min(...bounds.map((p) => p.x)),
    right: Math.max(...bounds.map((p) => p.x)),
    top: Math.min(...bounds.map((p) => p.y)),
    bottom: Math.max(...bounds.map((p) => p.y)),
  };
}

function cubeHeight(projection, w, ht) {
  // Fit the volume's proportions to this viewport once for the resting camera.
  // Turning the cube then preserves those proportions and uses one pixel scale.
  const { left, right, top, bottom } = projectedBounds(projection, cameraPoint(CUBE_CAMERA), 0);
  const height = (right - left) * ht / w - (bottom - top);
  return clamp(height / Math.cos(CUBE_CAMERA.pitch), 0.72, 2.7);
}

function frame(projection, camera, highest, w, ht) {
  const point = cameraPoint(camera);
  const { left, right, top, bottom } = projectedBounds(projection, point, highest);
  const scale = 0.96 * camera.zoom * Math.min(w / (right - left), ht / (bottom - top));
  return (x, y, z) => {
    const p = point(x, y, z);
    return {
      x: w / 2 + (camera.panX ?? 0) + (p.x - (left + right) / 2) * scale,
      y: ht / 2 + (camera.panY ?? 0) + (p.y - (top + bottom) / 2) * scale,
      depth: p.depth,
    };
  };
}

function mapFrame(projection, camera, width, height) {
  const [[west, south], , [east, north]] = projection.core;
  const scale = 0.96 * camera.zoom * Math.min(width / (east - west), height / (north - south));
  return (x, _year, z) => ({
    x: width / 2 + (camera.panX ?? 0) + x * scale,
    y: height / 2 + (camera.panY ?? 0) - z * scale,
    depth: 0,
  });
}

function path(ctx, points, { fill, stroke, weight = 1, close = false }) {
  if (!points.length) return;
  ctx.beginPath();
  points.forEach(({ x, y }, i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  if (close) ctx.closePath();
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = weight;
    ctx.stroke();
  }
}

function plotFloor(ctx, project, projection, basemap) {
  path(ctx, projection.floor.map(([x, z]) => project(x, 0, z)), {
    fill: token("--ground"), stroke: token("--hairline"), close: true,
  });
  const corners = projection.core.map(([x, z]) => project(x, 0, z));
  path(ctx, corners, { fill: token("--floor"), stroke: token("--map-line"), close: true });
  ctx.save();
  ctx.clip();
  plotBasemap(ctx, project, projection, basemap);
  ctx.restore();
}

function plotBasemap(ctx, project, projection, basemap, longitudeSpan = 0) {
  if (basemap) {
    const geographic = (lon, lat) => {
      const [x, z] = projection.linearXZ(lon, lat);
      return project(x, 0, z);
    };
    const origin = geographic(0, 0);
    const east = geographic(1, 0);
    const north = geographic(0, 1);
    const a = east.x - origin.x, b = east.y - origin.y;
    const c = north.x - origin.x, d = north.y - origin.y;
    ctx.save();
    ctx.transform(a, b, c, d, origin.x, origin.y);
    const scale = Math.sqrt(Math.abs(a * d - b * c));
    for (const shift of [-360, 0, 360]) {
      const [west, , east] = projection.win;
      if (east + longitudeSpan < basemap.bounds[0] + shift || west - longitudeSpan > basemap.bounds[2] + shift) continue;
      ctx.save();
      ctx.translate(shift, 0);
      for (const [outline, color, weight] of basemap.layers) {
        ctx.strokeStyle = token(color);
        ctx.lineWidth = weight / scale;
        ctx.stroke(outline);
      }
      ctx.restore();
    }
    ctx.restore();
  }
}

function basemapPaths(data) {
  if (!data) return null;
  const layers = [[data.rivers, "--map-river", 1], [data.borders, "--map-line", 0.65], [data.coast, "--map-line", 1]];
  return layers.map(([lines, color, weight]) => {
    const outline = new Path2D();
    for (const line of lines ?? []) {
      line.forEach(([lon, lat], index) => index ? outline.lineTo(lon, lat) : outline.moveTo(lon, lat));
    }
    return [outline, color, weight];
  });
}

export function ticksFor([first, last]) {
  if (first === last) return [first];
  const rough = (last - first) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const step = Math.max(1, magnitude * ([1, 2, 5, 10].find((f) => f * magnitude >= rough)));
  const ticks = [first];
  for (let year = (Math.floor(first / step) + 1) * step; year < last; year += step) {
    if (Math.min(year - first, last - year) >= (last - first) * 0.10) ticks.push(year);
  }
  return [...ticks, last];
}

function plotTimeFrame(ctx, project, projection, domain, heightFor, singleYearHeight, timeAxis, values = ticksFor(domain)) {
  const [x, z] = projection.core.reduce((left, corner) =>
    project(corner[0], 0, corner[1]).x < project(left[0], 0, left[1]).x ? corner : left);
  const elevated = (year) => domain[0] === domain[1] ? singleYearHeight : heightFor(year);
  const a = project(x, elevated(domain[0]), z);
  const b = project(x, elevated(domain[1]), z);
  const axis = token("--faint");
  const outline = token("--hairline");
  const ticks = values.map(year => ({ ...project(x, elevated(year), z), year }));
  if (domain[0] !== domain[1]) {
    const corners = projection.core.map(([u, v]) => [project(u, elevated(domain[0]), v), project(u, elevated(domain[1]), v)]);
    path(ctx, corners.map(([, top]) => top), { stroke: outline, close: true });
    for (const [bottom, top] of corners) path(ctx, [bottom, top], { stroke: outline });
    path(ctx, [a, b], { stroke: axis });
    for (const point of ticks) {
      path(ctx, [{ x: point.x - 4, y: point.y }, point], { stroke: axis });
    }
  } else {
    const level = projection.core.map(([u, v]) => project(u, singleYearHeight, v));
    path(ctx, level, { stroke: outline, close: true });
  }
  timeAxis?.(ticks);
}

function addTimeMark(batch, mark, color, selected, proposed, moving) {
  const { bottom, top, radius } = mark;
  const key = `${mark.part?.collectionId ?? ""}/${color}/${selected}/${proposed}`;
  if (!batch.has(key)) batch.set(key, {
    dots: new Path2D(), spans: new Path2D(), marks: [], stamps: new Set(), color, selected, proposed,
  });
  const brush = batch.get(key);
  if (moving) {
    const stamp = `${Math.round(top.x / 3)}/${Math.round(top.y / 3)}/${Math.round(bottom.y / 3)}/${radius}`;
    if (brush.stamps.has(stamp)) return;
    brush.stamps.add(stamp);
  } else brush.marks.push(mark);
  const interval = !mark.group.decade && mark.group.start !== mark.group.end;
  if (interval) {
    brush.spans.moveTo(top.x, top.y);
    brush.spans.lineTo(bottom.x, bottom.y);
    if (!moving) {
      for (const [{ x, y }, direction, continues] of [
        [top, 1, mark.continuesAfter], [bottom, -1, mark.continuesBefore],
      ]) {
        const tail = continues ? y + 3 * direction : y;
        brush.spans.moveTo(x - 2, tail);
        brush.spans.lineTo(x, y);
        brush.spans.lineTo(x + 2, tail);
      }
    }
    return;
  }
  const { x, y } = top;
  if (moving) {
    // Use inexpensive stamps during movement and restore the outlines when the camera stops.
    brush.dots.rect(x - radius * 0.8, y - radius * 0.8, radius * 1.6, radius * 1.6);
  } else {
    brush.dots.moveTo(x + radius, y);
    brush.dots.arc(x, y, radius, 0, Math.PI * 2);
  }
}

/** `dense` is for clouds of dots. Those behind show through, and around a chosen place the others step back. */
function drawTimeMarks(ctx, batch, screen, moving, dense = false) {
  const ordered = [...batch.values()].sort((a, b) => Number(a.selected) - Number(b.selected));
  const chosen = dense && ordered.some(({ selected }) => selected);
  for (const { dots, spans, marks, color, selected, proposed } of ordered) {
    const strength = selected ? 1 : chosen ? 0.25 : 1;
    ctx.fillStyle = color;
    ctx.setLineDash(proposed ? [3, 2] : []);
    ctx.lineWidth = selected ? 2 : 1;
    ctx.strokeStyle = selected ? token("--focus") : color;
    ctx.globalAlpha = 0.62 * strength;
    if (selected) ctx.globalAlpha = 1;
    ctx.stroke(spans);
    ctx.globalAlpha = (!dense ? 1 : selected ? 0.75 : DOT_FILL) * strength;
    if (moving) ctx.fill(dots);
    else {
      for (const { group, top, radius } of marks) {
        if (!group.decade && group.start !== group.end) continue;
        ctx.beginPath();
        ctx.arc(top.x, top.y, radius, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = strength * (selected || !dense ? 1 : 0.8);
      ctx.strokeStyle = token(selected ? "--focus" : "--ink");
      ctx.stroke(dots);
    }
    ctx.globalAlpha = 1;
    for (const mark of marks) screen.push(mark);
  }
  ctx.setLineDash([]);
}

export function paintGeographyFrame(paint, {
  w, ht, projection, camera, isCube, domain, basemap, moving, spatial, places, maxTotal, focused, color, timeAxis, topView,
  clipGeography = false, connectionOverlay = null, eventLayer = null, ruledPlace = null,
}) {
  const volume = isCube && !topView;
  const singleYear = domain && domain[0] === domain[1];
  const chartHeight = volume && !singleYear ? cubeHeight(projection, w, ht) : 0;
  const heightFor = domain && domain[0] !== domain[1]
    ? (year) => chartHeight * (year - domain[0]) / (domain[1] - domain[0])
    : () => 0;
  const project = volume ? frame(projection, camera, chartHeight, w, ht) : mapFrame(projection, camera, w, ht);
  if (volume) {
    plotFloor(paint, project, projection, basemap);
    if (domain) plotTimeFrame(paint, project, projection, domain, heightFor, 0, timeAxis, eventLayer?.ticks);
    else {
      const top = projection.core.map(([x, z]) => project(x, chartHeight, z));
      const stroke = token("--hairline");
      path(paint, top, { stroke, close: true });
      projection.core.forEach(([x, z], i) => path(paint, [project(x, 0, z), top[i]], { stroke }));
    }
  } else {
    paint.fillStyle = token("--floor");
    paint.fillRect(0, 0, w, ht);
    plotBasemap(paint, project, projection, basemap, 180);
  }
  const screen = [];
  let ruled = null;
  const timeBatch = new Map();
  let drawnMarks = 0;
  const [west, , east] = projection.win;
  const center = (west + east) / 2;
  const sorted = [...spatial.values()].map((place) => {
    const { lon, lat } = place;
    const wrapped = lon + 360 * Math.round((center - lon) / 360);
    if (clipGeography && !projection.inside(wrapped, lat)) return null;
    const [x, z] = volume ? projection.toXZ(wrapped, lat) : projection.linearXZ(wrapped, lat);
    const group = places.get(place.placeId);
    const entries = topView && !eventLayer ? [{ group, parts: [...group.parts.values()] }] : place.entries;
    return { ...place, entries, x, z, depth: project(x, 0, z).depth };
  }).filter(Boolean).sort((a, b) => b.depth - a.depth);
  if (eventLayer) {
    drawEventLayer(paint, project, heightFor, sorted, places, eventLayer.journey, focused, volume, screen, w, ht);
    return screen;
  }
  if (connectionOverlay) {
    const source = sorted.find(place => place.placeId === connectionOverlay.source);
    if (source) {
      const start = project(source.x, 0, source.z);
      paint.save();
      paint.setLineDash([4, 3]);
      for (const { placeId, x, z } of sorted) {
        if (connectionOverlay.targets.has(placeId)) {
          path(paint, [start, project(x, 0, z)], { stroke: token("--focus"), weight: 1.5 });
        }
      }
      paint.restore();
    }
  }
  if (volume) {
    for (const { placeId, entries, x, z } of sorted) {
      const entirePlace = focused?.group.key === places.get(placeId).key;
      for (const { group, parts, slots } of entries) {
        const start = Math.max(domain[0], group.start);
        const end = Math.min(domain[1], group.end);
        const middle = (start + end) / 2;
        const groupSelected = entirePlace || focused?.group.key === group.key
          || group.sourceKeys?.has(focused?.group.key) || focused?.group.sourceKeys?.has(group.key);
        parts.forEach((part, i) => {
          const offset = ((slots ? slots.indexOf(part.collectionId) : i) - ((slots?.length ?? parts.length) - 1) / 2) * 7;
          const bottom = project(x, heightFor(group.decade ? middle : start), z);
          const top = project(x, heightFor(group.decade ? middle : end), z);
          bottom.x += offset;
          top.x += offset;
          const selected = groupSelected
            && (!focused.part || focused.part.collectionId === part.collectionId);
          const segments = part.roleSegments ?? [{ role: part.collectionId, weight: part.ids.size, proposed: part.proposed }];
          segments.forEach((segment, i) => {
            const { role, weight, proposed } = segment;
            const shift = (i - (segments.length - 1) / 2) * 5;
            const radius = clamp(Math.round(2 + (group.decade ? Math.log2(1 + weight) : Math.sqrt(weight))), 3, 13);
            const mark = { group, part, segment, role, proposed, roleCount: segment.ids?.size, radius,
              bottom: { ...bottom, x: bottom.x + shift }, top: { ...top, x: top.x + shift },
              continuesBefore: group.start < domain[0], continuesAfter: group.end > domain[1] };
            drawnMarks += 1;
            addTimeMark(timeBatch, mark, color(role), Boolean(selected && matchesSegment(focused, segment)), Boolean(proposed), moving);
          });
        });
      }
    }
    drawTimeMarks(paint, timeBatch, screen, moving, drawnMarks > CLOUD);
    const activePlace = focused && sorted.find(place => place.placeId === focused.group.placeId);
    if (activePlace) {
      const { x, y } = project(activePlace.x, 0, activePlace.z);
      paint.beginPath();
      paint.arc(x, y, 5, 0, 2 * Math.PI);
      paint.strokeStyle = token("--focus");
      paint.lineWidth = 2;
      paint.stroke();
    }
    if (!moving && domain && chartHeight > 0) {
      ruled = sorted.find(place => place.placeId === ruledPlace) ?? activePlace
        ?? sorted.reduce((most, place) => !most || placeWeight(places.get(place.placeId)) > placeWeight(places.get(most.placeId)) ? place : most, null);
    }
  } else {
    drawMapMarks(paint, project, sorted, maxTotal, focused, color, screen, w);
  }
  if (volume) {
    const scale = ruled && columnScale(year => project(ruled.x, heightFor(year), ruled.z), domain, w);
    drawPlaceLabels(paint, project, sorted, places, w, ht, scale ? [scale.foot] : []);
    if (scale) drawColumnYears(paint, scale, domain, places.get(ruled.placeId).label);
  }
  else drawMapLabels(paint, project, sorted, places, screen, focused, w, ht);
  return screen;
}

/** Round years between the first and the last one, as close as their figures allow. */
function columnTicks([first, last], length) {
  const apart = years => length * years / (last - first);
  const step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find(years => apart(years) >= 26) ?? 2000;
  const ticks = [first];
  for (let year = (Math.floor(first / step) + 1) * step; year < last; year += step) {
    if (apart(year - first) >= 20 && apart(last - year) >= 16) ticks.push(year);
  }
  return [...ticks, last];
}

function columnScale(at, domain, width) {
  const low = at(domain[0]), high = at(domain[1]);
  if (low.y - high.y < 60) return null;
  const side = low.x < width - 80 ? 1 : -1;
  const line = low.x + side * 18;
  return { at, low, high, side, line, foot: { left: side > 0 ? line : line - 42, top: low.y - 7, width: 42 } };
}

/** A scale of years beside the column of one place, on the side with more room, headed by its name. */
function drawColumnYears(paint, { at, low, high, side, line }, domain, name) {
  paint.save();
  paint.font = '600 12px "Inter", sans-serif';
  paint.textBaseline = "middle";
  paint.textAlign = side > 0 ? "left" : "right";
  const stroke = token("--focus");
  path(paint, [{ x: line, y: low.y }, { x: line, y: high.y }], { stroke, weight: 1.5 });
  paint.fillStyle = token("--ink");
  paint.lineJoin = "round";
  // The ground around the letters keeps them readable without hiding the dots beside them.
  const write = (text, x, y) => {
    paint.strokeStyle = token("--ground");
    paint.lineWidth = 4;
    paint.strokeText(text, x, y);
    paint.fillText(text, x, y);
  };
  for (const year of columnTicks(domain, low.y - high.y)) {
    const { y } = at(year);
    path(paint, [{ x: line, y }, { x: line + side * 5, y }], { stroke, weight: 1.5 });
    write(String(year), line + side * 8, y);
  }
  write(name, line, high.y - 16);
  paint.restore();
}

function drawEventLayer(paint, project, heightFor, projectedPlaces, places, journey, focused, volume, screen, width, height) {
  const points = new Map(projectedPlaces.map(({ placeId, x, z }) => [placeId, project(x, 0, z)]));
  const color = token("--ink");
  paint.save();
  paint.setLineDash([2, 4]);
  for (let i = 1; i < journey.length; i += 1) {
    const from = points.get(journey[i - 1]);
    const to = points.get(journey[i]);
    if (from && to) path(paint, [from, to], { stroke: color });
  }
  paint.restore();
  const batch = new Map();
  const selected = places.get(focused?.group.placeId);
  if (volume) {
    for (const { entries, x, z } of projectedPlaces) {
      for (const { group } of entries) {
        const bottom = project(x, heightFor(group.start), z);
        const top = project(x, heightFor(group.end), z);
        addTimeMark(batch, { group, bottom, top, radius: 5 }, color, focused?.group === group, false, false);
      }
    }
    drawTimeMarks(paint, batch, screen, false);
    const anchors = [...points].map(([placeId, top]) => ({ group: places.get(placeId), top, radius: 2 }));
    paint.fillStyle = color;
    for (const { top, radius } of anchors) {
      paint.beginPath();
      paint.arc(top.x, top.y, radius, 0, 2 * Math.PI);
      paint.fill();
    }
    drawMapLabels(paint, project, projectedPlaces, places, anchors, { group: selected }, width, height);
  } else {
    for (const [placeId, top] of points) {
      const group = places.get(placeId);
      addTimeMark(batch, { group, bottom: top, top, radius: 6 }, color, selected === group, false, false);
    }
    drawTimeMarks(paint, batch, screen, false);
    drawMapLabels(paint, project, projectedPlaces, places, screen, { group: selected }, width, height);
  }
}

function matchesSegment(focused, segment) {
  return !focused?.segment || (focused.segment.role === segment.role && focused.segment.proposed === segment.proposed);
}

function drawMapMarks(paint, project, projectedPlaces, maxTotal, focused, color, screen, width) {
  const entries = projectedPlaces.flatMap(({ x, z, entries }) =>
    entries.map(({ group, parts }) => ({ group, parts, point: project(x, 0, z) })));
  entries.sort((a, b) => b.group.ids.size - a.group.ids.size);
  for (const { group, parts, point } of entries) {
    const radius = Math.max(2, Math.sqrt(group.ids.size / maxTotal) * clamp(width / 28, 12, 24));
    const wedges = parts.flatMap(part => (part.roleSegments ??
      [{ role: part.collectionId, weight: part.ids.size, proposed: part.proposed }])
      .map(segment => ({ segment, part })));
    let start = 0;
    for (const { segment, part } of wedges) {
      const { role, weight, proposed } = segment;
      const end = start + 2 * Math.PI * weight / group.ids.size;
      const selected = focused?.group.key === group.key && (!focused.part || focused.part === part)
        && matchesSegment(focused, segment);
      paint.beginPath();
      if (wedges.length > 1) paint.moveTo(point.x, point.y);
      paint.arc(point.x, point.y, radius, start, end);
      paint.closePath();
      paint.fillStyle = color(role);
      paint.fill();
      paint.globalAlpha = 1;
      paint.strokeStyle = token(selected ? "--focus" : "--ink");
      paint.lineWidth = selected ? 2 : 1;
      paint.setLineDash(proposed ? [3, 2] : []);
      paint.stroke();
      screen.push({ group, part, segment, role, proposed, roleCount: segment.ids?.size, top: point, radius, sector: [start, end] });
      start = end;
    }
  }
  paint.setLineDash([]);
}

function drawMapLabels(paint, project, projectedPlaces, places, marks, focused, width, height) {
  const selected = focused?.group;
  const candidates = projectedPlaces.slice().sort((a, b) => {
    const aSelected = Number(places.get(a.placeId) === selected);
    const bSelected = Number(places.get(b.placeId) === selected);
    return bSelected - aSelected || placeWeight(places.get(b.placeId)) - placeWeight(places.get(a.placeId));
  });
  const radii = new Map(marks.map(mark => [mark.group, mark.radius]));
  paint.font = '500 12px "Inter", sans-serif';
  paint.textAlign = "left";
  paint.textBaseline = "top";
  paint.fillStyle = token("--ink");
  const labels = [];
  const lineHeight = 14;
  const limit = width < 480 ? 5 : 14;
  for (const { placeId, x, z } of candidates) {
    const point = project(x, 0, z);
    if (point.x < 0 || point.x > width || point.y < 0 || point.y > height) continue;
    const group = places.get(placeId);
    const textWidth = paint.measureText(group.label).width;
    const gap = (radii.get(group) ?? 2) + 4;
    const offsets = (distance) => [
      [distance, -7], [-distance - textWidth, -7], [-textWidth / 2, distance], [-textWidth / 2, -distance - lineHeight],
      [distance, distance], [-distance - textWidth, distance],
    ];
    const positions = group === selected ? [...offsets(gap), ...offsets(gap + 22)] : offsets(gap);
    for (const [dx, dy] of positions) {
      const left = point.x + dx, top = point.y + dy;
      const right = left + textWidth, bottom = top + lineHeight;
      if (left < 3 || right > width - 3 || top < 2 || bottom > height - 3) continue;
      if (labels.some(label => label.left < right + 5 && label.right + 5 > left
        && label.top < bottom + 2 && label.bottom + 2 > top)) continue;
      if (marks.some(({ top: mark, radius }) => Math.hypot(
        mark.x - clamp(mark.x, left, right), mark.y - clamp(mark.y, top, bottom),
      ) < radius + 2)) continue;
      labels.push({ left, top, right, bottom });
      if (group === selected && Math.max(Math.abs(dx), Math.abs(dy)) > gap + lineHeight) {
        const x = clamp(point.x, left, right), y = clamp(point.y, top, bottom);
        const distance = Math.hypot(x - point.x, y - point.y);
        if (distance > gap + 3) {
          const fraction = (gap - 2) / distance;
          path(paint, [{ x: point.x + (x - point.x) * fraction, y: point.y + (y - point.y) * fraction },
            { x, y }], { stroke: token("--focus") });
        }
      }
      paint.fillText(group.label, left, top);
      break;
    }
    if (labels.length === limit) break;
  }
}

const placeWeight = place => place.ids?.size ?? place.events.length;

function drawPlaceLabels(paint, project, projectedPlaces, places, width, height, reserved = []) {
  const candidates = projectedPlaces.slice()
    .sort((a, b) => placeWeight(places.get(b.placeId)) - placeWeight(places.get(a.placeId)));
  paint.font = '500 12px "Inter", sans-serif';
  paint.textBaseline = "top";
  paint.textAlign = "left";
  paint.fillStyle = token("--ink");
  const labels = [...reserved];
  const limit = width < 480 ? 5 : 12;
  for (const { placeId, x, z } of candidates) {
    const point = project(x, 0, z);
    const left = point.x + 6;
    const top = point.y + 7;
    if (point.x < 0 || point.y < 0 || left >= width - 3 || top + 14 > height - 3) continue;
    const text = places.get(placeId).label;
    const labelWidth = paint.measureText(text).width;
    if (left + labelWidth > width - 3 || labels.some((label) => Math.abs(label.top - top) < 14 &&
        label.left < left + labelWidth + 7 && left < label.left + label.width + 7)) continue;
    labels.push({ top, left, width: labelWidth });
    paint.fillText(text, left, top);
    if (labels.length === limit + reserved.length) break;
  }
}

export function pickGeographyMark(screen, x, y) {
  let closest = null;
  let best = Infinity;
  for (let i = screen.length - 1; i >= 0; i -= 1) {
    const mark = screen[i];
    const { bottom, top, radius } = mark;
    if (mark.sector) {
      const angle = (Math.atan2(y - top.y, x - top.x) + 2 * Math.PI) % (2 * Math.PI);
      if (angle >= mark.sector[0] && angle <= mark.sector[1]
        && Math.hypot(x - top.x, y - top.y) <= radius + 3) return mark;
    } else {
      const interval = !mark.group.decade && mark.group.start !== mark.group.end;
      const dx = interval ? bottom.x - top.x : 0;
      const dy = interval ? bottom.y - top.y : 0;
      const length = dx * dx + dy * dy;
      const fraction = length ? clamp(((x - top.x) * dx + (y - top.y) * dy) / length, 0, 1) : 0;
      const distance = Math.hypot(x - top.x - fraction * dx, y - top.y - fraction * dy);
      // Favour a visible dot over a nearby line while keeping a wide hit area for intervals.
      const score = distance + (interval ? 2 : 0);
      if (distance <= radius + 3 && score < best) {
        closest = mark;
        best = score;
      }
    }
  }
  return closest;
}

const categoryFloor = { floor: [[-1, -0.65], [1, -0.65], [1, 0.65], [-1, 0.65]] };
categoryFloor.core = categoryFloor.floor;

export function paintCategoryFrame(paint, { width, height, camera, model, color, label, focused }) {
  const { cells, domain } = model;
  const chartHeight = cubeHeight(categoryFloor, width, height);
  const project = frame(categoryFloor, camera, chartHeight, width, height);
  const scale = domain && domain[0] !== domain[1]
    ? year => chartHeight * (year - domain[0]) / (domain[1] - domain[0])
    : () => chartHeight * 0.45;
  if (domain) plotTimeFrame(paint, project, categoryFloor, domain, scale, chartHeight * 0.45, ticks => {
    paint.fillStyle = token("--muted");
    paint.font = '500 12px "Inter", sans-serif';
    paint.textBaseline = "middle";
    paint.textAlign = "right";
    for (const tick of ticks) paint.fillText(String(tick.year), Math.max(34, tick.x - 8), tick.y);
  });
  const batch = new Map(), screen = [];
  for (const { type, bounds: [left, near, right, far], groups } of cells) {
    const fill = color(type);
    paint.globalAlpha = 0.13;
    path(paint, [[left, near], [right, near], [right, far], [left, far]].map(([x, z]) => project(x, 0, z)),
      { fill, close: true });
    paint.globalAlpha = 1;
    path(paint, [[left, near], [right, near], [right, far], [left, far]].map(([x, z]) => project(x, 0, z)),
      { stroke: token("--hairline"), close: true });
    const center = project((right + left) / 2, 0, (near + far) / 2);
    paint.font = '600 12px "Inter", sans-serif';
    paint.textAlign = "center";
    paint.textBaseline = "middle";
    paint.fillStyle = token("--ink");
    const span = Math.hypot(project(left, 0, near).x - project(right, 0, far).x,
      project(left, 0, near).y - project(right, 0, far).y);
    if (span > paint.measureText(label(type)).width + 8) paint.fillText(label(type), center.x, center.y);
    for (const group of groups.values()) {
      const location = offsetForInterval(group);
      const x = left + (right - left) * location[0], z = near + (far - near) * location[1];
      const top = project(x, scale(Math.min(domain[1], group.end)), z);
      const bottom = project(x, scale(Math.max(domain[0], group.start)), z);
      const radius = clamp(2 + Math.sqrt(group.ids.size), 2.5, 9);
      const mark = { group, part: { collectionId: type, ids: group.ids }, top, bottom, radius,
        continuesBefore: group.start < domain[0], continuesAfter: group.end > domain[1] };
      addTimeMark(batch, mark, fill, group.key === focused, group.proposed, false);
    }
  }
  drawTimeMarks(paint, batch, screen, false);
  return screen;
}

function offsetForInterval({ start, end }) {
  const hash = Math.imul(start, 0x9e3779b1) ^ Math.imul(end, 0x85ebca77);
  return [0.1 + (hash & 255) / 320, 0.12 + ((hash >>> 8) & 255) / 350];
}
