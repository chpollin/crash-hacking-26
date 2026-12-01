// Usage: node tests/site/workspace-browser.cjs [S2-data-directory] [S3-data-directory]
// Desktop acceptance. Each data directory contains workspace.json.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");
const real = require("./fixtures/workspace-real-pair.json");

const site = path.resolve(__dirname, "../../site");
const output = path.resolve(site, "../data/site/qa/workspace-desktop");
const contentTypes = {
  ".css": "text/css", ".html": "text/html", ".js": "text/javascript", ".json": "application/json",
  ".png": "image/png", ".svg": "image/svg+xml", ".woff2": "font/woff2",
};

function serve(dataRoot) {
  const requests = [];
  const blocked = new Set();
  const url = "http://workspace.test";
  async function asset(route) {
    try {
      const { origin, pathname } = new URL(route.request().url());
      if (origin !== url) return route.abort();
      const isData = pathname.startsWith("/data/");
      const root = isData ? dataRoot : site;
      const relative = isData ? pathname.slice(6) : pathname.slice(1) || "index.html";
      const file = path.resolve(root, decodeURIComponent(relative));
      if (!file.startsWith(root + path.sep) || blocked.has(pathname)) {
        requests.push({ path: pathname, status: 404, bytes: 0 });
        return route.fulfill({ status: 404, body: "" });
      }
      const info = await fs.stat(file);
      if (!info.isFile()) return route.fulfill({ status: 404, body: "" });
      requests.push({ path: pathname, status: 200, bytes: info.size });
      await route.fulfill({
        path: file, contentType: contentTypes[path.extname(file)] ?? "application/octet-stream",
      });
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
      await route.fulfill({ status: 404, body: "" });
    }
  }
  return { url, requests, blocked, asset };
}

async function desktop(browser, dataRoot, check) {
  const local = serve(path.resolve(dataRoot));
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  // Keep the corpus tests deterministic and avoid requesting remote previews.
  await context.route("**/*", local.asset);
  const page = await context.newPage();
  page.setDefaultTimeout(7500);
  await page.addInitScript(() => {
    const prototype = CanvasRenderingContext2D.prototype;
    const { fillText, clearRect } = prototype;
    const samples = window.workspaceCanvas = { labels: [], rotationMs: [], pending: null };
    prototype.clearRect = function (...args) {
      if (this.canvas.parentElement?.matches(".wg-scene")) samples.labels = [];
      if (this.canvas.parentElement?.matches(".wg-scene") && samples.pending !== null) {
        const start = samples.pending;
        samples.pending = null;
        // The next animation frame follows the entire draw, including all marks.
        requestAnimationFrame(() => samples.rotationMs.push(performance.now() - start));
      }
      return clearRect.apply(this, args);
    };
    prototype.fillText = function (label, ...args) {
      if (this.canvas.parentElement?.matches(".wg-scene")) samples.labels.push(String(label));
      return fillText.call(this, label, ...args);
    };
    document.addEventListener("pointermove", event => {
      if (event.buttons === 1 && event.target.matches(".wg-scene canvas") && samples.pending === null) {
        samples.pending = performance.now();
      }
    }, true);
  });
  page.on("pageerror", error => errors.push(error.message));
  try {
    await check(page, local);
    assert.deepEqual(errors, [], "Unhandled browser errors");
  } catch (error) {
    await screenshot(page, "failed");
    console.error("Browser errors before failure:", errors);
    throw error;
  } finally {
    await context.close();
  }
}

const button = (root, name) => root.getByRole("button", { name, exact: true });
const key = (root, value) => root.locator(`[data-key="${value}"]`);
const collection = (page, id) => page.locator(`.collection-row[data-collection="${id}"]`);
const nav = (page, name) => page.getByRole("navigation").getByRole("link", { name, exact: true });
const placed = { collections: { A: ["photo"], B: ["photo"] }, connection: { kind: "place", role: "depicted" } };
const workUrl = (base, view, work) => base + "/?" + new URLSearchParams({ view, work: JSON.stringify(work) });

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(output, `${name}.png`) });
}

async function cubeYears(page, first, last) {
  await page.waitForFunction(([expectedFirst, expectedLast]) =>
    [expectedFirst, expectedLast].every(year => window.workspaceCanvas.labels.includes(String(year))), [first, last]);
  const years = await page.evaluate(() => window.workspaceCanvas.labels.filter(label => /^-?\d+$/.test(label)).map(Number));
  assert.deepEqual([Math.min(...years), Math.max(...years)], [first, last]);
}

async function ids(page, expected) {
  const rows = page.locator(".ws-explorer tbody tr[data-record-id]");
  await page.locator(".ws-explorer-status").waitFor();
  const actual = async () => rows.evaluateAll(items =>
    items.map(row => row.dataset.recordId).sort());
  const sorted = [...expected].sort();
  const deadline = Date.now() + 5000;
  while (JSON.stringify(await actual()) !== JSON.stringify(sorted) && Date.now() < deadline) {
    await page.waitForTimeout(20);
  }
  assert.deepEqual(await actual(), sorted, "Rendered Explorer IDs");
}

async function pagedIds(page, expected) {
  const rows = page.locator(".ws-explorer tbody tr[data-record-id]");
  await rows.first().waitFor();
  const found = [];
  const next = button(page.locator(".ws-explorer-pages"), "Next");
  const previous = button(page.locator(".ws-explorer-pages"), "Previous");
  const initialId = await rows.first().getAttribute("data-record-id");
  const firstResultVisible = () => rows.first().evaluate((row) => {
    const pane = row.closest(".workspace-main").getBoundingClientRect();
    const bounds = row.getBoundingClientRect();
    return bounds.top >= pane.top - 1 && bounds.bottom <= pane.bottom + 1
      && row.contains(document.activeElement);
  });
  let changedPage = false;
  while (true) {
    found.push(...await rows.evaluateAll(items => items.map(row => row.dataset.recordId)));
    if (!(await next.count()) || !(await next.isEnabled())) break;
    await next.click();
    changedPage = true;
    assert.ok(await firstResultVisible(), "Next reveals and focuses the first result");
  }
  assert.deepEqual(found.sort(), [...expected].sort(), "Explorer IDs across every page");
  if (changedPage) {
    while (await previous.isEnabled()) {
      await previous.press("Enter");
      assert.ok(await firstResultVisible(), "Previous reveals and focuses the first result");
    }
    assert.equal(await rows.first().getAttribute("data-record-id"), initialId);
  }
}

// Independently spell out the synthetic evidence and expected IDs from §8.
async function fixture() {
  const root = path.join(output, "fixture");
  await fs.mkdir(root, { recursive: true });
  const buildVersion = "spec-8";
  const write = (target, value) => fs.writeFile(path.join(root, target), JSON.stringify({ buildVersion, ...value }));
  const claim = (id, role = "depicted", ref = 0) => ({
    id, role, ref, origin: "institution", status: "asserted", identityStatus: "confirmed",
    label: id === "graz" ? "Graz" : "Wien", sourceField: "description",
    verbatim: id === "graz" ? "Graz" : "Wien", coordinateSource: "authority",
    lat: id === "graz" ? 47.07 : 48.21, lon: id === "graz" ? 15.44 : 16.37,
  });
  const object = (id, types, places, start, end = start) => ({
    id, collectionId: id[0], title: id, sortTitle: id, types, places, people: [], detail: 0,
    fields: [...new Set(places.length ? ["place", ...places.map(place => place.role)] : []),
      ...(start ? ["date"] : [])],
    resolvedFields: [...new Set(places.length ? ["place", ...places.map(place => place.role)] : [])],
    time: start ? { start, end, role: "creation", status: "asserted",
      raw: start === end ? String(start) : `${start}–${end}` } : null,
  });
  const records = [
    object("A1", ["photo"], [claim("graz"), claim("graz", "depicted", 1)], 1900),
    object("A2", ["photo"], [claim("vienna", "creation")]),
    object("A3", ["letter"], [], 1905),
    object("B1", ["photo"], [claim("graz")], 1910, 1912),
    object("B2", ["photo"], [claim("vienna")], 1920),
    object("C1", ["photo"], [claim("vienna")], 1930),
  ];
  const collections = await Promise.all(["A", "B", "C", "D"].map(async (id, colorIndex) => {
    const objects = records.filter(record => record.collectionId === id);
    const index = `${id}-index.json`;
    const detail = `${id}-detail.json`;
    await write(index, { objects });
    await write(detail, { objects: Object.fromEntries(objects.map(record => [
      record.id, { ...record, sourceUrl: `https://example.invalid/${record.id}`,
        originalFields: record.places.length ? { description: record.places[0].verbatim } : {} },
    ])) });
    const typeCounts = Object.fromEntries(["photo", "letter"].map(type => [
      type, objects.filter(record => record.types.includes(type)).length,
    ]));
    const profile = Object.fromEntries(["place", "date", "depicted"].map(field => [field, {
      present: objects.filter(record => record.fields.includes(field)).length,
      resolved: objects.filter(record => record.resolvedFields.includes(field)).length,
    }]));
    return { id, name: id, institution: id, color: ["#8b2033", "#206c87", "#624095", "#405055"][colorIndex],
      count: objects.length, typeCounts, profile, index: [index], details: [detail] };
  }));
  const directory = Object.fromEntries(records.map(record => [record.id, [record.collectionId, 0]]));
  await write("ids.json", { objects: directory });
  await write("workspace.json", {
    schemaVersion: 1, testData: true, dataStand: "Constructed acceptance case", collections,
    ids: { a1: "ids.json", a2: "ids.json", a3: "ids.json", b1: "ids.json", b2: "ids.json", c1: "ids.json" },
    pictogramUnit: 1,
    types: [{ id: "photo", label: "Photograph" }, { id: "letter", label: "Letter" }],
    fields: [{ id: "place", label: "Place", sources: ["description"] }, { id: "depicted", label: "Depicted place", role: "depicted", sources: ["description"] },
      { id: "date", label: "Dating" }],
  });
  return root;
}

const dataPaths = local => local.requests.filter(item => item.path.startsWith("/data/")).map(item => item.path);

async function checkCloud(card, unit, expected, showMarks = true) {
  assert.equal(await card.locator(".collection-pictogram-group:not(.collection-types li *)").count(), 0);
  const figure = card.locator(".collection-types");
  if (!showMarks) {
    assert.equal(await card.locator(".collection-pictogram-mark").count(), 0);
    return;
  }
  const groups = await figure.locator(".collection-pictogram-group").evaluateAll(items => items.map(group => ({
    type: group.dataset.type,
    count: Number(group.dataset.count),
    marks: group.querySelectorAll("svg.collection-pictogram-mark").length,
    partials: group.querySelectorAll(".collection-pictogram-fraction").length,
    subunit: group.classList.contains("collection-pictogram-subunit"),
  })).sort((a, b) => a.type.localeCompare(b.type)));
  const fractions = await figure.locator(".collection-pictogram-fraction").evaluateAll(marks => marks.map(mark => ({
    type: mark.parentElement.dataset.type,
    opacity: Number(getComputedStyle(mark.firstElementChild).opacity),
    outlineDash: getComputedStyle(mark.firstElementChild).strokeDasharray,
    filledDash: getComputedStyle(mark.lastElementChild).strokeDasharray,
    clip: getComputedStyle(mark.lastElementChild).clipPath,
  })));
  for (const { type, opacity, outlineDash, filledDash, clip } of fractions) {
    assert.notEqual(outlineDash, "none", "Remainder outline has a dashed stroke");
    assert.equal(filledDash, "none", "The proportional fill uses a solid stroke");
    assert.ok(opacity > 0 && opacity < 1, "The unfilled outline stays visible and lighter than a full symbol");
    const percentage = clip.match(/([\d.]+)%/);
    const hidden = 100 * (1 - (expected[type] % unit) / unit);
    assert.ok(percentage && Math.abs(Number(percentage[1]) - hidden) < 0.001, "Proportional clipping for " + type);
  }
  assert.deepEqual(groups, Object.entries(expected).filter(([, count]) => count > 0).map(([type, count]) => ({
    type, count, marks: Math.ceil(count / unit), partials: Number(count % unit !== 0), subunit: count < unit,
  })).sort((a, b) => a.type.localeCompare(b.type)));
}
async function dismiss(page, opener) {
  await page.keyboard.press("Escape");
  await page.waitForFunction(expected => document.activeElement?.dataset.key === expected, opener);
}

async function checkCollections(page, local) {
  await page.goto(local.url);
  const a = collection(page, "A");
  await a.waitFor();
  assert.match(await a.locator(".collection-object-count").innerText(), /3 objects/);
  assert.equal(await page.locator("[data-collection] details").count(), 0);
  const selection = key(a, "selection-A");
  assert.equal(await selection.isChecked(), false);
  assert.deepEqual(dataPaths(local), ["/data/workspace.json"]);
  await key(a, "field-A-depicted").waitFor();
  await key(a, "type-A-photo").waitFor();
  await checkCloud(a, 1, { photo: 2, letter: 1 });
  await checkCloud(collection(page, "B"), 1, { photo: 2, letter: 0 });
  const empty = collection(page, "D");
  assert.match(await empty.locator(".collection-object-count").innerText(), /0 objects/);
  assert.equal(await empty.locator(".collection-pictogram-mark").count(), 0);
  await empty.locator(".collection-fields li").first().getByText("—", { exact: true }).waitFor();
  assert.equal(await page.locator('[data-key^="whole-"]').count(), 0);
  assert.equal(await a.locator("input:checked").count(), 0);
  assert.equal(await page.getByRole("dialog").count(), 0);
  assert.deepEqual(dataPaths(local), ["/data/workspace.json"]);
  await screenshot(page, "fixture-collections");
  const photo = key(a, "type-A-photo");
  await photo.press("Space");
  assert.equal(await selection.evaluate(input => input.indeterminate), true);
  assert.equal(await photo.isChecked(), true);
  await photo.press("Space");
  assert.equal(await selection.evaluate(input => input.indeterminate || input.checked), false);
  await selection.press("Space");
  assert.equal(await selection.isChecked(), true);
  assert.equal(await page.evaluate(() => document.activeElement?.dataset.key), "selection-A");

  const letter = key(a, "type-A-letter");
  await letter.press("Space");
  await key(a, "reset-types-A").press("Enter");
  await key(a, "reset-types-A").waitFor({ state: "hidden" });
  assert.equal(await photo.isChecked(), true);
  assert.equal(await a.locator(".collection-object-count").innerText(), "3 objects");
  await letter.press("Space");
  assert.equal(await selection.evaluate(input => input.indeterminate), true);
  assert.equal(await photo.isChecked(), true);
  const filter = page.getByRole("searchbox", { name: "Filter by institution" });
  const order = await page.locator("[data-collection]").evaluateAll(cards => cards.map(card => card.dataset.collection));
  await filter.fill("b");
  await a.waitFor({ state: "hidden" });
  assert.equal(await page.locator(".collection-selected-names strong").innerText(), "Selected: A");
  await filter.fill("missing institution");
  await page.getByText("No matching institutions.", { exact: true }).waitFor();
  await filter.fill("");
  assert.deepEqual(await page.locator("[data-collection]").evaluateAll(cards => cards.map(card => card.dataset.collection)), order);
  assert.equal(await photo.isChecked(), true);
  await filter.fill("b");
  await key(page, "remove-hidden-A").press("Enter");
  assert.equal(await filter.evaluate(input => input === document.activeElement), true);
  await filter.fill("");
  assert.equal(await photo.isChecked(), false);
  await photo.press("Space");
  for (const [field, percentage] of [["place", "100%"], ["date", "50%"], ["depicted", "50%"]]) {
    const row = a.locator("li").filter({ has: key(page, "field-A-" + field) });
    await row.getByText(percentage, { exact: true }).waitFor();
  }
  await checkCloud(a, 1, { photo: 2, letter: 1 });
  await screenshot(page, "fixture-collection-details");
  assert.equal(dataPaths(local).some(path => /detail|[BC]-index/.test(path)), false);
  await key(a, "field-A-depicted").press("Enter");
  const field = a.locator(".collection-inline-evidence");
  await field.getByText("1 / 2 objects with a value, 1 with a resolved entity").waitFor();
  await field.getByText("Graz", { exact: true }).waitFor();
  assert.equal(await field.getByRole("link", { name: "A1" }).getAttribute("href"), "https://example.invalid/A1");
  assert.equal(dataPaths(local).filter(path => path === "/data/A-detail.json").length, 1);
  const article = await a.elementHandle();
  const openedEvidence = await field.elementHandle();
  const otherCollection = key(page, "selection-C");
  await otherCollection.evaluate(input => input.click());
  await page.waitForFunction(() => !document.querySelector('[data-key="collection-open-full"]').disabled);
  assert.equal(await article.evaluate(node => node === document.querySelector('[data-collection="A"]')), true);
  assert.equal(await openedEvidence.evaluate(node => node.isConnected && node.contains(document.activeElement)), true);
  await otherCollection.evaluate(input => input.click());
  assert.equal(await openedEvidence.evaluate(node => node.isConnected && node.contains(document.activeElement)), true);
  await screenshot(page, "fixture-collection-field");
  await dismiss(page, "field-A-depicted");
  await field.waitFor({ state: "hidden" });
  await key(page, "connection-toggle").press("Enter");
  await key(page, "connection-kind").selectOption("place");
  local.blocked.add("/data/B-index.json");
  const panel = collection(page, "B");
  await key(panel, "preview-B").press("Enter");
  const retry = key(panel, "retry-candidate-B");
  await retry.waitFor();
  assert.equal(await panel.getByText(/0 shared keys/).count(), 0);
  local.blocked.clear();
  await retry.press("Enter");
  await panel.getByText(/1 shared key/).waitFor();
  await panel.getByText(/Graz/).first().waitFor();
  assert.equal(await panel.getByText(/Wien/).count(), 0);

  await key(panel, "type-B-photo").check();
  await key(page, "selection-C").click();

  await key(page, "connection-compare").click();
  await page.locator(".collection-footer").getByText(/No qualifying key/).waitFor();
  assert.equal(await key(page, "collection-open-full").isEnabled(), true);
  await key(page, "connection-kind").selectOption("period");
  await key(page, "connection-role").selectOption("creation");
  await key(page, "connection-from").fill("1900");
  await key(page, "connection-to").fill("1930");
  await key(page, "connection-compare").click();
  await page.getByText("1 shared key, 4 unique objects", { exact: true }).waitFor();
  await page.locator(".collection-shared-inline").getByText("Map: 4, Space-time cube: 4", { exact: true }).waitFor();
  await key(page, "connection-kind").selectOption("place");
  await key(page, "collection-open-full").click();
  await ids(page, ["A1", "A2", "B1", "B2", "C1"]);
  await nav(page, "Collections").click();
  await key(page, "selection-C").click();
  await page.waitForFunction(() => !document.querySelector('[data-key="collection-open-full"]').disabled);
  await key(page, "collection-open-full").press("Enter");
  await nav(page, "Explorer").click();
  await ids(page, ["A1", "A2", "B1", "B2"]);
  return page.url();
}
async function checkFailure(page, local) {
  local.blocked.add("/data/B-index.json");
  await page.goto(workUrl(local.url, "map", { ...placed, scope: "shared" }));
  const retry = button(page, "Retry");
  await retry.waitFor();
  assert.equal(await button(page, "Save to basket").count(), 0, "Incomplete selections cannot enter the basket");
  assert.equal(await page.getByText(/No qualifying key/).count(), 0, "Failed lookup is not an empty intersection");
  await screenshot(page, "fixture-error");
  local.blocked.clear();
  await retry.press("Enter");
  await page.locator(".wg-coverage").waitFor();
  assert.match(await page.locator(".wg-coverage").innerText(), /2 (of|\/) 2/);

  let release;
  const delayed = new Promise(resolve => { release = resolve; });
  const path = "**/B-index.json";
  const slowShard = async route => { await delayed; await local.asset(route); };
  await page.route(path, slowShard);
  try {
    const request = page.waitForRequest(path);
    await page.goto(workUrl(local.url, "map", { ...placed, scope: "shared" }));
    await request;
    await nav(page, "Explorer").click();
    release();
    await ids(page, ["A1", "B1"]);
    assert.equal(await page.locator(".wg-stage").count(), 0, "A late map load cannot replace Explorer");
  } finally {
    release();
    await page.unroute(path, slowShard);
  }
}

async function checkSelection(page, local, full) {
  await nav(page, "Map").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /3 (of|\/) 4/);
  await screenshot(page, "fixture-map-full");
  await nav(page, "Space-time cube").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /3 (of|\/) 4/);
  await button(page, "Unplotted objects").click();
  await ids(page, ["A2"]);
  await nav(page, "Collections").click();
  const collectionA = collection(page, "A");
  const selection = key(collectionA, "selection-A");
  await selection.waitFor();
  assert.equal(await selection.evaluate(input => input.indeterminate), true);
  assert.equal(await collectionA.locator(".collection-object-count").innerText(), "2 objects");
  assert.equal(await page.locator(".collection-selected-names").innerText(), "Selected: A, B");
  await screenshot(page, "fixture-collection-selection");
  const committedWork = new URL(page.url()).searchParams.get("work");
  await key(collectionA, "reset-types-A").press("Enter");
  assert.equal(new URL(page.url()).searchParams.get("work"), committedWork);
  await selection.press("Space");
  assert.equal(await selection.isChecked(), false);
  assert.equal(await page.evaluate(() => document.activeElement?.dataset.key), "selection-A");
  assert.equal(await page.locator(".collection-selected-names").innerText(), "Selected: B");
  await key(page, "collection-cancel").press("Enter");
  await nav(page, "Explorer").click();
  await ids(page, ["A1", "A2", "B1", "B2"]);
  await nav(page, "Collections").click();
  assert.equal(await selection.evaluate(input => input.indeterminate), true);
  assert.equal(await collectionA.locator(".collection-object-count").innerText(), "2 objects");
  assert.equal(await page.locator(".collection-selected-names").innerText(), "Selected: A, B");
  await key(page, "connection-toggle").click();
  await key(page, "connection-compare").click();
  await key(page, "collection-open-shared").click();
  await nav(page, "Space-time cube").click();
  await page.locator(".wg-coverage").waitFor();
  assert.match(await page.locator(".wg-coverage").innerText(), /2 (of|\/) 2/);
  await cubeYears(page, 1900, 1912);
  await screenshot(page, "fixture-cube-shared");
  await nav(page, "Map").click();
  const scene = page.locator(".wg-scene");
  await scene.waitFor();
  await scene.press("PageDown");
  await page.getByRole("tooltip").filter({ hasText: /Graz/ }).waitFor();
  await scene.press("Enter");
  const focus = page.locator(".wg-focus");
  await focus.waitFor();
  assert.match(await focus.locator("h2").innerText(), /Graz/);
  const mapUrl = page.url();
  await page.keyboard.press("Escape");
  await focus.waitFor({ state: "hidden" });
  assert.equal(await scene.evaluate(node => node === document.activeElement), true);

  await scene.press("PageDown");
  await scene.press("Enter");
  await button(focus, "View in Explorer").press("Enter");
  await ids(page, ["A1", "B1"]);
  await page.reload();
  await ids(page, ["A1", "B1"]);
  await page.goBack();
  await page.waitForURL(mapUrl);
  await page.goForward();
  await ids(page, ["A1", "B1"]);

  await nav(page, "Map").click();
  await page.locator(".wg-list summary").click();
  const a = button(page.locator(".wg-segments"), "A (1)");
  await button(page.locator(".wg-segments"), "B (1)").waitFor();
  await a.press("Enter");
  await page.keyboard.press("Escape");
  assert.equal(await a.evaluate(node => node === document.activeElement), true);
  await page.locator(".wg-list summary").click();
  await page.waitForFunction(() => window.workspaceCanvas.labels.includes("Graz"));
  const point = await scene.locator("canvas").evaluate(canvas => {
    const box = canvas.getBoundingClientRect();
    const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
    const face = [];
    for (let i = 0; i < data.length; i += 4) {
      if (data[i] === 139 && data[i + 1] === 32 && data[i + 2] === 51) face.push(i / 4);
    }
    if (!face.length) return null;
    const mid = face[Math.floor(face.length / 2)];
    return {
      x: box.left + (mid % canvas.width) * box.width / canvas.width,
      y: box.top + Math.floor(mid / canvas.width) * box.height / canvas.height,
    };
  });
  assert.ok(point, "Rendered Graz segment A has the catalogue colour");
  await page.mouse.move(point.x, point.y);
  await page.getByRole("tooltip").filter({ hasText: /Graz.*A \(1\)/ }).waitFor();
  await page.mouse.click(point.x, point.y);
  assert.deepEqual(await focus.locator(".wg-breakdown strong").allTextContents(), ["1"]);
  await screenshot(page, "fixture-segment");
  await button(focus, "Save to basket").press("Enter");
  await button(focus, "Save to basket").click();
  await button(focus, "View in Explorer").click();
  await ids(page, ["A1"]);
  await button(page, "Basket").click();
  await ids(page, ["A1"]);

  await nav(page, "Collections").click();
  await key(page, "type-A-photo").uncheck();
  await key(page, "collection-open-full").click();
  await nav(page, "Explorer").click();
  await ids(page, ["B1", "B2"]);
  await button(page, "Basket").click();
  await ids(page, ["A1"]);
  await page.getByText("Outside the working set", { exact: true }).waitFor();
  await page.reload();
  await ids(page, ["A1"]);
  await screenshot(page, "fixture-basket");
  await page.evaluate(() => localStorage.setItem("crash-hacking-26:basket", JSON.stringify(["A1", "retired-id"])));
  await page.reload();
  await ids(page, ["A1", "retired-id"]);
  await page.getByText("Unavailable in this data release", { exact: true }).waitFor();

  await page.goto(full);
  await ids(page, ["A1", "A2", "B1", "B2"]);
  const a1 = page.locator('tr[data-record-id="A1"]');
  local.blocked.add("/data/A-detail.json");
  await button(a1, "A1").click();
  const dialog = page.getByRole("dialog");
  const retry = button(dialog, "Retry");
  await retry.waitFor();
  local.blocked.clear();
  await retry.press("Enter");
  await dialog.getByRole("link", { name: "Open original record", exact: true }).waitFor();
  await page.keyboard.press("Escape");
  assert.equal(await button(a1, "A1").evaluate(node => node === document.activeElement), true);
  const search = page.getByRole("searchbox", { name: "Search title or place" });
  await search.fill("wien");
  await ids(page, ["A2", "B2"]);
  await search.fill("");
  await ids(page, ["A1", "A2", "B1", "B2"]);
  await page.goto(workUrl(local.url, "map", { collections: { A: ["letter"] } }));
  assert.match(await page.locator(".wg-coverage").innerText(), /0 (of|\/) 1/);
  await button(page, "View in Explorer").click();
  await ids(page, ["A3"]);
  await nav(page, "Space-time cube").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /0 (of|\/) 1/);
}

async function checkS2(page, local) {
  await page.goto(local.url);
  await checkRealCatalogue(page, local, "s2", "300", /137,747/);
  const initialDetails = dataPaths(local).filter(path => path.includes("/detail-")).length;
  for (const id of real.S2.collections) {
    const panel = collection(page, id);
    await key(panel, "type-" + id + "-photo").check();
  }
  await key(page, "connection-toggle").press("Enter");
  await key(page, "connection-compare").press("Enter");
  await key(page, "collection-open-shared").waitFor();
  await page.waitForFunction(() => !document.querySelector('[data-key="collection-open-shared"]').disabled);
  await collection(page, real.S2.collections[0]).scrollIntoViewIfNeeded();
  await screenshot(page, "s2-collections-selected");
  const sharedKeys = page.locator(".collection-footer .collection-shared-keys");
  await sharedKeys.getByText("Albertina (11), Museum der Moderne Salzburg (17)", { exact: true }).waitFor();
  const evidence = sharedKeys.locator('[data-key^="evidence-"]').first();
  const opener = await evidence.getAttribute("data-key");
  await evidence.press("Enter");
  const inline = page.locator(".collection-footer .collection-inline-evidence");
  await inline.getByRole("heading", { name: "Albertina (11)", exact: true }).waitFor();
  assert.equal(dataPaths(local).filter(path => path.includes("/detail-")).length, initialDetails);
  await inline.locator('[data-key^="source-"]').first().press("Enter");
  await inline.getByRole("link").first().waitFor();
  assert.equal(dataPaths(local).filter(path => path.includes("/detail-")).length, initialDetails + 1);
  assert.equal(await page.getByRole("dialog").count(), 0);
  await button(inline, "Close").press("Enter");
  await page.waitForFunction(expected => document.activeElement?.dataset.key === expected, opener);
  await key(page, "collection-open-shared").press("Enter");
  await pagedIds(page, Object.values(real.S2.expectedIds).flat());
  await screenshot(page, "s2-photographs");

  // S2 production graph independently confirms five and nine publication-place claims for Vienna.
  const viennaIds = [
    "6e1cda4d-f540-4bf3-b675-2a53ebd45f7b", "8adbb7cb-59c2-4052-bb9d-fc1db5e92afb",
    "12f47cbb-47f3-43c8-8ea5-feaf784dab63", "0a3aae2b-0196-4899-8c38-adb71c87098e",
    "dff620ac-7858-4314-b6ac-e1e28115448b", "cbc950a3-acc0-462a-908c-ef9a5b4e6b26",
    "b1b265d1-6812-4255-95d8-e69c6c21f8b9", "00521636-368e-40ae-a9f2-5a3879820eaa",
    "c1ad1117-160d-412a-b109-bb2fd1f1dd9f", "62b5c4c7-5de9-4981-9199-d7e9cb0b353c",
    "0a8ac0a2-e16c-4a63-b34e-af4cbd17437b", "92889ff1-f203-4f6c-a9bd-af988d1c2b9f",
    "63c9fae0-cd22-4979-9ef4-1ee2631bf111", "d376cd22-15f1-4760-bce7-211ea67d2739",
  ];
  await page.goto(workUrl(local.url, "map", {
    collections: { "franziskanerkloster-graz": null, "wienbibliothek-im-rathaus": ["book"] },
    scope: "shared", keys: ["kp:place/gnd-4066009-6"],
    connection: { kind: "place", role: "publication" },
  }));
  assert.match(await page.locator(".wg-coverage").innerText(), /14 of 14/);
  const scene = page.locator(".wg-scene");
  await scene.press("PageDown");
  await scene.press("Enter");
  const focus = page.locator(".wg-focus");
  assert.match(await focus.locator("h2").innerText(), /Wien/);
  assert.deepEqual((await focus.locator(".wg-breakdown strong").allTextContents()).sort(), ["5", "9"]);
  await button(focus, "View in Explorer").press("Enter");
  await pagedIds(page, viennaIds);
  await nav(page, "Space-time cube").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /8 of 14/);
  await cubeYears(page, 1514, 1848);
  await screenshot(page, "s2-vienna-cube");
}

async function checkS3(page, local) {
  const [first, second] = real.S3.collections;
  const [graz] = Object.keys(real.S3.shared);
  const work = { collections: { [first]: null, [second]: ["letter"] }, scope: "shared", keys: [graz],
    connection: { kind: "place", role: "publication" } };
  await page.goto(workUrl(local.url, "map", work));
  assert.match(await page.locator(".wg-coverage").innerText(), /37 of 37/);
  await page.locator(".wg-list summary").click();
  await button(page.locator(".wg-rows"), "Graz, 37 objects").click();
  const focus = page.locator(".wg-focus");
  assert.deepEqual(await focus.locator(".wg-breakdown strong").allTextContents(), ["31", "6"]);
  await focus.locator("summary").click();
  assert.match(await focus.locator(".wg-source-summary").innerText(), /Place of publication/);
  await screenshot(page, "s3-graz-map");
  await button(focus, "View in Explorer").press("Enter");
  await pagedIds(page, Object.values(real.S3.expectedIds).flat());
  await nav(page, "Space-time cube").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /6 of 37/);
  await cubeYears(page, 1865, 1900);
  await screenshot(page, "s3-graz-cube");
  await page.locator(".wg-list summary").click();
  await page.locator(".wg-rows li > button").first().click();
  await button(focus, "View entire place").press("Enter");
  await button(focus, "View in Explorer").press("Enter");
  await pagedIds(page, Object.keys(real.S3.dateRanges));
  const example = "a154f11c-d10e-46e2-b0cf-adfa95a7ec12";
  await key(page, "record-" + example).click();
  const detail = page.getByRole("dialog");
  const reference = detail.getByText(real.S3.statementRefs[example], { exact: true });
  await reference.scrollIntoViewIfNeeded();
  await detail.getByText("No identified person. See original fields.", { exact: true }).waitFor();
  await detail.getByText(/Kienzl, Wilhelm.*d-nb\.info\/gnd\/118777149/).waitFor();
  await detail.getByText(/Mahler, Gustav.*d-nb\.info\/gnd\/118576291/).waitFor();
  await screenshot(page, "s3-graz-evidence");
}

async function checkRealCatalogue(page, local, release, count, labelCount) {
  const albertina = collection(page, "albertina");
  await albertina.waitFor();
  assert.equal(await page.locator(".collection-row").count(), 35);
  assert.equal(await page.locator(".collection-row .collection-website[href]").count(), 35);
  const website = collection(page, "graz-museum").getByRole("link", { name: /Visit Graz Museum/ });
  assert.equal(await website.getAttribute("href"), "https://www.grazmuseum.at/");
  assert.equal(await website.getAttribute("target"), "_blank");
  const countNode = albertina.locator(".collection-object-count");
  assert.match(await countNode.innerText(), new RegExp("^" + count + "\\b"));
  assert.match(await countNode.getAttribute("aria-label"), labelCount);

  await key(albertina, "field-albertina-date").waitFor();
  assert.deepEqual(local.requests.filter(item => item.path.startsWith("/data/")).map(item => item.path),
    ["/data/workspace.json"]);
  for (const width of [1280, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    const columns = await page.locator(".collection-row").evaluateAll(cards => {
      const firstTop = cards[0].getBoundingClientRect().top;
      return cards.filter(card => Math.abs(card.getBoundingClientRect().top - firstTop) < 1).length;
    });
    console.log(release, width, columns, "columns");
    assert.ok(columns >= 3, "At least three collection cards share the first row");
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  const unit = release === "s2" ? 5 : 2000;
  const legend = page.locator(".collection-pictogram-legend");
  assert.equal(await legend.count(), 1);
  assert.ok((await legend.innerText()).includes(unit.toLocaleString("en")));
  await checkCloud(collection(page, "austrian-centre-for-digital-humanities"), unit, { undetermined: 5 }, release === "s2");
  if (release === "s3") {
    await checkCloud(collection(page, "ooe-landes-kultur-gmbh"), unit, { specimen: 184713 });
  }
  await screenshot(page, release + "-collections");
  if (release === "s3") {
    const dense = collection(page, "ooe-landes-kultur-gmbh");
    await dense.scrollIntoViewIfNeeded();
    await screenshot(page, "s3-collections-largest");
    await albertina.scrollIntoViewIfNeeded();
  }
  const expectedTypes = release === "s2"
    ? { drawing: "102", photo: "11", print: "42", undetermined: "145" }
    : { book: "33", drawing: "42,128", painting: "6", photo: "5,338", print: "19,808", undetermined: "70,434" };
  await checkCloud(albertina, unit, Object.fromEntries(Object.entries(expectedTypes)
    .map(([type, formatted]) => [type, Number(formatted.replaceAll(",", ""))])));
  const expectedDate = release === "s2" ? "261 / 300" : "117,772 / 137,747";
  for (const [type, count] of Object.entries(expectedTypes)) {
    const row = albertina.locator(".collection-types li").filter({ has: key(page, "type-albertina-" + type) });
    await row.locator("svg path").first().waitFor({ state: "attached" });
    assert.ok((await row.innerText()).includes(count), "Exact count for " + type);
  }
  const dateRow = albertina.locator("li").filter({ has: key(page, "field-albertina-date") });
  await dateRow.getByText(release === "s2" ? "87%" : "85%", { exact: true }).waitFor();
  assert.ok((await key(albertina, "field-albertina-date").getAttribute("aria-label")).includes(expectedDate));
  const recordedRow = albertina.locator(".collection-fields li").filter({ has: key(page, "field-albertina-objectType") });
  await recordedRow.getByRole("button", { name: /Type recorded/ }).waitFor();
  await recordedRow.getByText("100%", { exact: true }).waitFor();
  const unknown = albertina.locator(".collection-types li").filter({ has: key(page, "type-albertina-undetermined") });
  assert.match(await unknown.innerText(), release === "s2" ? /48%/ : /51%/);
  const small = collection(page, "austrian-centre-for-digital-humanities");
  await small.locator(".collection-fields li").filter({ has: key(page, "field-austrian-centre-for-digital-humanities-objectType") }).getByText("100%", { exact: true }).waitFor();
  assert.equal(await page.locator(".collection-page [aria-haspopup=dialog]").count(), 0);
  assert.deepEqual(dataPaths(local), ["/data/workspace.json"]);
  const recordedKey = "field-austrian-centre-for-digital-humanities-objectType";
  await key(small, recordedKey).press("Enter");
  const source = small.locator(".collection-inline-evidence");
  await source.getByText("5 / 5 objects with a value, 0 with a normalized type", { exact: true }).waitFor();
  await source.getByText("edm:type", { exact: true }).waitFor();
  await source.getByText("TEXT", { exact: true }).waitFor();
  await dismiss(page, recordedKey);
}
async function measureS3(page, local, dataRoot) {
  const manifest = JSON.parse(await fs.readFile(path.join(dataRoot, "workspace.json"), "utf8"));
  const largest = manifest.collections.reduce((max, row) => row.count > max.count ? row : max);
  let start = performance.now();
  await page.goto(local.url);
  await collection(page, largest.id).waitFor();
  const startup = {
    milliseconds: Math.round(performance.now() - start),
    resources: [...local.requests],
  };
  await checkRealCatalogue(page, local, "s3", "137,747", /137,747/);
  const initialBytes = startup.resources.reduce((bytes, item) => bytes + item.bytes, 0);
  const phaseStart = local.requests.length;
  start = performance.now();
  await key(collection(page, largest.id), "selection-" + largest.id).click();
  await page.waitForFunction(() => {
    const open = document.querySelector('[data-key="collection-open-full"]');
    return open && !open.disabled;
  }, null, { timeout: 60000 });
  const selectionMs = Math.round(performance.now() - start);
  const selectionResources = local.requests.slice(phaseStart);
  const commitStart = local.requests.length;
  start = performance.now();
  await key(page, "collection-open-full").click();
  const explorerStatus = page.locator(".ws-explorer-status");
  await explorerStatus.waitFor({ timeout: 60000 });
  assert.ok((await explorerStatus.innerText()).includes(largest.count.toLocaleString("en")));
  const commitMs = Math.round(performance.now() - start);
  const commitResources = local.requests.slice(commitStart);
  assert.equal(commitResources.filter(item => largest.index.includes(item.path.slice(6))).length, 0,
    "Committing a prepared selection reuses its index");
  const explorerSearch = await page.getByRole("searchbox", { name: "Search title or place" }).evaluate((input) =>
    ["a", "al", "", "a"].map((query) => {
      input.value = query;
      const start = performance.now();
      input.dispatchEvent(new Event("input", { bubbles: true }));
      return {
        query,
        milliseconds: Math.round(performance.now() - start),
        result: document.querySelector(".ws-explorer-status").textContent,
      };
    }));
  assert.equal(explorerSearch[0].result, explorerSearch[3].result);
  assert.equal(explorerSearch[2].result, `Working set (${largest.count.toLocaleString("en")} objects)`);
  // The biggest collection is mostly specimens. Use Vienna's larger mapped holding for drawing latency.
  const rotationCollection = manifest.collections.find(row => row.id === "wienbibliothek-im-rathaus") ?? largest;
  await page.goto(workUrl(local.url, "map", {
    collections: { [rotationCollection.id]: null }, placeRole: "all", includeProposed: true,
  }));
  const canvas = page.locator(".wg-scene canvas");
  await canvas.waitFor({ timeout: 60000 });
  await page.waitForFunction(() => window.workspaceCanvas.labels.length > 0);
  const { x, y, width, height } = await canvas.boundingBox();
  await page.mouse.move(x + width * 0.4, y + height * 0.55);
  await page.mouse.down();
  await page.mouse.move(x + width * 0.54, y + height * 0.51, { steps: 24 });
  await page.mouse.up();
  await page.waitForFunction(() => window.workspaceCanvas.rotationMs.length > 4);
  const rotationMs = await page.evaluate(() => window.workspaceCanvas.rotationMs.map(Math.round));
  const sorted = [...rotationMs].sort((a, b) => a - b);
  const rotationP50Ms = sorted[Math.floor(sorted.length / 2)];
  const rotationP95Ms = sorted[Math.ceil(sorted.length * 0.95) - 1];
  await screenshot(page, "s3-dense-map");
  const report = { buildVersion: manifest.buildVersion, collection: largest.id, count: largest.count,
    startup, initialBytes, selectionMs, commitMs, explorerSearch,
    selectionBytes: selectionResources.reduce((bytes, item) => bytes + item.bytes, 0),
    commitBytes: commitResources.reduce((bytes, item) => bytes + item.bytes, 0),
    rotationCollection: rotationCollection.id, rotationObjects: rotationCollection.count,
    rotationMs, rotationP50Ms, rotationP95Ms,
    coverage: await page.locator(".wg-coverage").innerText() };
  await fs.writeFile(path.join(output, "performance.json"), JSON.stringify(report, null, 2));
  console.log("Full OPEN performance:", JSON.stringify({
    collection: report.collection, count: report.count, initialBytes, selectionMs, commitMs, explorerSearch,
    selectionBytes: report.selectionBytes, commitBytes: report.commitBytes,
    rotationCollection: report.rotationCollection,
    rotationObjects: report.rotationObjects, rotationP50Ms, rotationP95Ms, coverage: report.coverage,
  }));
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    await desktop(browser, await fixture(), async (page, local) => {
      const full = await checkCollections(page, local);
      await checkSelection(page, local, full);
      await checkFailure(page, local);
    });
    console.log("Desktop workbench acceptance passed for the constructed case.");
    const [s2, s3] = process.argv.slice(2);
    if (s2) {
      await desktop(browser, s2, checkS2);
      console.log("Desktop workbench acceptance passed for the real S2 photography and Vienna pairs.");
    }
    if (s3) {
      await desktop(browser, s3, checkS3);
      console.log("Desktop workbench acceptance passed for the real S3 publication-place pair.");
      await desktop(browser, s3, (page, local) => measureS3(page, local, s3));
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
