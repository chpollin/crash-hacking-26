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

async function cubeYears(page, first, last, expectedInitial) {
  const scale = page.getByRole("complementary", { name: "Catalogue dates" });
  await scale.waitFor();
  const bounds = async () => {
    const ticks = (await scale.locator("li").allTextContents()).map(Number);
    return [Math.min(...ticks), Math.max(...ticks)];
  };
  if (expectedInitial) assert.deepEqual(await bounds(), expectedInitial);
  await page.locator(".wg-years summary").click();
  await page.getByRole("spinbutton", { name: "First year", exact: true }).fill(String(first));
  await page.getByRole("spinbutton", { name: "Last year", exact: true }).fill(String(last));
  await button(page, "Apply years").click();
  await scale.getByText(String(first), { exact: true }).waitFor();
  assert.deepEqual(await bounds(), [first, last]);
}

async function ids(page, expected) {
  const rows = page.locator(".ws-explorer tbody tr[data-record-id], .ws-search-result[data-record-id]");
  await page.locator(".ws-explorer-status, .ws-search-status").waitFor();
  const actual = async () => rows.evaluateAll(items =>
    items.map(row => row.dataset.recordId).sort());
  const sorted = [...expected].sort();
  const deadline = Date.now() + 5000;
  while (JSON.stringify(await actual()) !== JSON.stringify(sorted) && Date.now() < deadline) {
    await page.waitForTimeout(20);
  }
  assert.deepEqual(await actual(), sorted, "Rendered Explore IDs");
}

async function pagedIds(page, expected) {
  const grouped = page.locator(".ws-search-result[data-record-id]");
  await grouped.or(page.locator(".ws-explorer tbody tr[data-record-id]")).first().waitFor();
  if (await grouped.count()) {
    const more = button(page, "Show more results");
    while (await more.count()) await more.press("Enter");
    await ids(page, expected);
    return;
  }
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
  assert.deepEqual(found.sort(), [...expected].sort(), "Explore IDs across every page");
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
  const { searchBucket } = await import("../../site/workspace/search-data.js");
  await write("search-terms.json", { terms: { wien: [1, 4, 5] } });
  await write("search-page.json", { start: 0, objects: records.map(record => [
    record.id, record.collectionId, record.title, record.types,
    record.time?.start ?? null, record.time?.end ?? null, [],
    record.places.map(place => place.label), [], [], Boolean(record.places.length),
    Boolean(record.places.length && record.time), [],
  ]) });
  await write("workspace.json", {
    schemaVersion: 1, testData: true, dataStand: "Constructed acceptance case", collections,
    ids: { a1: "ids.json", a2: "ids.json", a3: "ids.json", b1: "ids.json", b2: "ids.json", c1: "ids.json" },
    pictogramUnit: 1,
    types: [{ id: "photo", label: "Photograph" }, { id: "letter", label: "Letter" }],
    fields: [{ id: "place", label: "Place", sources: ["description"] }, { id: "depicted", label: "Depicted place", role: "depicted", sources: ["description"] },
      { id: "date", label: "Dating" }],
    search: { schemaVersion: 1, encoding: "tuple-v1", pageSize: records.length, count: records.length,
      terms: { [searchBucket("wien")]: "search-terms.json" }, pages: ["search-page.json"] },
  });
  return root;
}

const dataPaths = local => local.requests.filter(item => item.path.startsWith("/data/")).map(item => item.path);

async function checkQuantities(card, expected) {
  const rows = card.locator(".collection-types li");
  const actual = await rows.evaluateAll(items => items.map(row => ({
    type: row.querySelector("[data-type]").dataset.type,
    icons: row.querySelectorAll("svg").length,
    quantityIcons: row.querySelectorAll(".collection-type-quantity svg").length,
    count: row.querySelector(".collection-type-quantity .num")?.textContent,
  })).sort((a, b) => a.type.localeCompare(b.type)));
  assert.deepEqual(actual, Object.entries(expected).filter(([, count]) => count > 0).map(([type, count]) => ({
    type, icons: 1, quantityIcons: 1, count: count.toLocaleString("en"),
  })).sort((a, b) => a.type.localeCompare(b.type)));
  assert.doesNotMatch(await rows.allInnerTexts().then(texts => texts.join(" ")), /%/);
}
async function dismiss(page, opener) {
  await page.keyboard.press("Escape");
  await page.waitForFunction(expected => document.activeElement?.dataset.key === expected, opener);
}

async function checkCollections(page, local) {
  await page.goto(local.url + "/?view=collections");
  const a = collection(page, "A");
  await a.waitFor();
  assert.match(await a.locator(".collection-object-count").innerText(), /3 objects/);
  assert.equal(await page.locator("[data-collection] details").count(), 0);
  const selection = key(a, "selection-A");
  assert.equal(await selection.isChecked(), false);
  assert.deepEqual(dataPaths(local), ["/data/workspace.json"]);
  await key(a, "field-A-depicted").waitFor();
  const placeCoverage = key(a, "field-A-place");
  const idleColor = await placeCoverage.evaluate(button => getComputedStyle(button).color);
  await placeCoverage.hover();
  await page.getByRole("tooltip").filter({ hasText: /^Place, 2 \/ 3$/ }).waitFor();
  const hoverColor = await placeCoverage.evaluate(button => getComputedStyle(button).color);
  assert.notEqual(hoverColor, idleColor);
  await placeCoverage.press("Escape");
  await page.getByRole("tooltip").waitFor({ state: "hidden" });
  const depictedCoverage = key(a, "field-A-depicted");
  await placeCoverage.focus();
  await page.keyboard.press("Tab");
  assert.equal(await depictedCoverage.evaluate(node => document.activeElement === node), true);
  await page.getByRole("tooltip").filter({ hasText: /^Depicted place, 1 \/ 3$/ }).waitFor();
  assert.equal(await depictedCoverage.evaluate(button => getComputedStyle(button).color), hoverColor);
  await page.keyboard.press("Escape");
  await page.getByRole("tooltip").waitFor({ state: "hidden" });
  await key(a, "type-A-photo").waitFor();
  await checkQuantities(a, { photo: 2, letter: 1 });
  await checkQuantities(collection(page, "B"), { photo: 2, letter: 0 });
  const empty = collection(page, "D");
  assert.match(await empty.locator(".collection-object-count").innerText(), /0 objects/);
  await checkQuantities(empty, {});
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
  assert.equal(await page.getByRole("searchbox", { name: "Filter by institution" }).count(), 0);
  assert.equal(await page.getByRole("heading", { name: "Collections", exact: true }).count(), 0);
  for (const [field, percentage] of [["place", "100%"], ["date", "50%"], ["depicted", "50%"]]) {
    const row = key(a, "field-A-" + field);
    await row.getByText(percentage, { exact: true }).waitFor();
  }
  await checkQuantities(a, { photo: 2, letter: 1 });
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
  await page.getByText("4 matching objects", { exact: true }).waitFor();
  await page.locator(".collection-shared-inline").getByText("4 objects with an eligible place, 4 also with a date.", { exact: true }).waitFor();
  await key(page, "connection-kind").selectOption("place");
  await button(page.locator(".collection-footer"), "Open in Explore").click();
  await ids(page, ["A1", "A2", "B1", "B2", "C1"]);
  const params = new URL(page.url()).searchParams;
  assert.equal(params.get("view"), "explore");
  assert.equal(params.get("scope"), "collections");
  await nav(page, "Collections").click();
  await key(page, "selection-C").click();
  await page.waitForFunction(() => !document.querySelector('[data-key="collection-open-full"]').disabled);
  await key(page, "collection-open-full").press("Enter");
  await nav(page, "Explore").click();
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
    await nav(page, "Explore").click();
    release();
    await ids(page, ["A1", "B1"]);
    assert.equal(await page.locator(".wg-stage").count(), 0, "A late map load cannot replace Explore");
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
  await page.locator(".wg-legend summary").click();
  await button(page, "Unplotted objects").click();
  await ids(page, ["A2"]);
  await nav(page, "Collections").click();
  const collectionA = collection(page, "A");
  const selection = key(collectionA, "selection-A");
  await selection.waitFor();
  assert.equal(await selection.evaluate(input => input.indeterminate), true);
  assert.equal(await collectionA.locator(".collection-object-count").innerText(), "2 of 3 records selected");
  assert.equal(await page.locator(".collection-selected-names").innerText(), "Selected: A, B");
  await screenshot(page, "fixture-collection-selection");
  const committedWork = new URL(page.url()).searchParams.get("work");
  await key(collectionA, "reset-types-A").press("Enter");
  assert.equal(new URL(page.url()).searchParams.get("work"), committedWork);
  await selection.press("Space");
  assert.equal(await selection.isChecked(), false);
  assert.equal(await page.evaluate(() => document.activeElement?.dataset.key), "selection-A");
  assert.equal(await page.locator(".collection-selected-names").innerText(), "Selected: B");
  assert.equal(await page.getByRole("button", { name: "Cancel", exact: true }).count(), 0);
  await nav(page, "Explore").click();
  await ids(page, ["B1", "B2"]);
  await page.goto(full);
  await nav(page, "Collections").click();
  assert.equal(await selection.evaluate(input => input.indeterminate), true);
  assert.equal(await collectionA.locator(".collection-object-count").innerText(), "2 of 3 records selected");
  assert.equal(await page.locator(".collection-selected-names").innerText(), "Selected: A, B");
  await key(page, "connection-toggle").click();
  await key(page, "connection-compare").click();
  await key(page, "collection-open-shared").click();
  await nav(page, "Space-time cube").click();
  await page.locator(".wg-coverage").waitFor();
  assert.match(await page.locator(".wg-coverage").innerText(), /2 (of|\/) 2/);
  await cubeYears(page, 1900, 1912, [1900, 1912]);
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
  await button(focus, "View objects").press("Enter");
  await ids(page, ["A1", "B1"]);
  await page.reload();
  await ids(page, ["A1", "B1"]);
  await page.goBack();
  await page.waitForURL(mapUrl);
  await button(focus, "View objects").waitFor();
  assert.equal(await button(focus, "View objects").evaluate(node => document.activeElement === node), true);
  await page.goForward();
  await ids(page, ["A1", "B1"]);

  await nav(page, "Map").click();
  await page.locator(".wg-legend summary").click();
  await button(page, "Find a place").click();
  const a = button(page.locator(".wg-segments"), "A (1)");
  await button(page.locator(".wg-segments"), "B (1)").waitFor();
  await a.press("Enter");
  await page.keyboard.press("Escape");
  assert.equal(await a.evaluate(node => node === document.activeElement), true);
  await page.locator(".wg-list summary").click();
  await page.waitForFunction(() => window.workspaceCanvas.labels.includes("Graz"));
  const depicted = await page.getByText("Depicted place", { exact: true })
    .locator("..").locator(".wg-swatch").evaluate(swatch =>
      getComputedStyle(swatch).backgroundColor.match(/\d+/g).map(Number));
  const point = await scene.locator("canvas").evaluate((canvas, color) => {
    const box = canvas.getBoundingClientRect();
    const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
    const face = [];
    for (let i = 0; i < data.length; i += 4) {
      if (data[i] === color[0] && data[i + 1] === color[1] && data[i + 2] === color[2]) face.push(i / 4);
    }
    if (!face.length) return null;
    const mid = face[Math.floor(face.length * 0.75)];
    return {
      x: box.left + (mid % canvas.width) * box.width / canvas.width,
      y: box.top + Math.floor(mid / canvas.width) * box.height / canvas.height,
    };
  }, depicted);
  assert.ok(point, "Rendered Graz sectors match the depicted-place legend");
  await page.mouse.move(point.x, point.y);
  await page.getByRole("tooltip").filter({ hasText: /Graz.*1 object.*A.*Depicted place/ }).waitFor();
  await page.mouse.click(point.x, point.y);
  await button(focus, "View object").waitFor();
  await screenshot(page, "fixture-segment");
  await button(focus, "Save to basket").press("Enter");
  await button(focus, "Remove from basket").waitFor();
  await button(focus, "View object").click();
  await ids(page, ["A1"]);
  await page.locator("#workspace-basket").click();
  await ids(page, ["A1"]);
  await page.goBack();
  await ids(page, ["A1"]);
  await page.goBack();
  await button(focus, "View object").waitFor();
  assert.equal(await button(focus, "View object").evaluate(node => document.activeElement === node), true);

  await nav(page, "Collections").click();
  await key(page, "type-A-photo").uncheck();
  await key(page, "collection-open-full").click();
  await nav(page, "Explore").click();
  await ids(page, ["B1", "B2"]);
  await page.locator("#workspace-basket").click();
  await ids(page, ["A1"]);
  await page.getByRole("status").filter({ hasText: /^1 saved object, 1 collection$/ }).waitFor();
  await page.reload();
  await ids(page, ["A1"]);
  await screenshot(page, "fixture-basket");
  await page.evaluate(() => localStorage.setItem("crash-hacking-26:basket", JSON.stringify(["A1", "retired-id"])));
  await page.reload();
  await ids(page, ["A1", "retired-id"]);
  await page.getByText("Unavailable in this data release", { exact: true }).waitFor();

  await page.goto(full);
  await ids(page, ["A1", "A2", "B1", "B2"]);
  const a1 = page.locator('.ws-search-result[data-record-id="A1"]');
  local.blocked.add("/data/A-detail.json");
  const a1Title = a1.getByRole("link", { name: "A1", exact: true });
  await a1Title.click();
  const dialog = page.locator(".ws-explorer-detail");
  const retry = button(dialog, "Retry");
  await retry.waitFor();
  local.blocked.clear();
  await retry.press("Enter");
  await dialog.getByRole("link", { name: "Open original record", exact: true }).waitFor();
  await page.keyboard.press("Escape");
  assert.equal(await a1Title.evaluate(node => node === document.activeElement), true);
  const search = page.getByRole("combobox", { name: "Search these objects" });
  await search.fill("wien");
  await button(page, "Find").click();
  const hits = page.locator(".ws-search-result .ws-search-record");
  await hits.first().waitFor();
  assert.deepEqual(await hits.evaluateAll(links => links.map(link =>
    new URL(link.href).searchParams.get("record")).sort()), ["A2", "B2"]);
  assert.deepEqual(await page.locator(".ws-search-geography a").allTextContents(),
    ["Map (2)", "Space-time cube (1)"]);
  const searchParams = new URL(page.url()).searchParams;
  assert.equal(searchParams.get("view"), "explore");
  assert.equal(searchParams.get("scope"), "work-search");
  await search.fill("");
  await button(page, "Find").click();
  await ids(page, ["A1", "A2", "B1", "B2"]);
  await page.goto(workUrl(local.url, "map", { collections: { A: ["letter"] } }));
  assert.match(await page.locator(".wg-coverage").innerText(), /0 (of|\/) 1/);
  await button(page, "View objects").click();
  await ids(page, ["A3"]);
  await nav(page, "Space-time cube").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /0 (of|\/) 1/);
}

async function checkS2(page, local) {
  await page.goto(local.url + "/?view=collections");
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
  await button(focus, "View objects").press("Enter");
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
  await page.locator(".wg-legend summary").click();
  await button(page, "Find a place").click();
  await button(page.locator(".wg-rows"), "Graz, 37 objects").click();
  const focus = page.locator(".wg-focus");
  assert.deepEqual(await focus.locator(".wg-breakdown strong").allTextContents(), ["31", "6"]);
  await focus.locator("summary").press("Enter");
  assert.match(await focus.locator(".wg-source-summary").innerText(), /Place of publication/);
  await screenshot(page, "s3-graz-map");
  await button(focus, "View objects").press("Enter");
  await pagedIds(page, Object.values(real.S3.expectedIds).flat());
  await nav(page, "Space-time cube").click();
  assert.match(await page.locator(".wg-coverage").innerText(), /6 of 37/);
  await cubeYears(page, 1865, 1900);
  await screenshot(page, "s3-graz-cube");
  await page.locator(".wg-list summary").click();
  await page.locator(".wg-rows li > button").first().click();
  await button(focus, "All objects in Graz").press("Enter");
  await button(focus, "View objects").press("Enter");
  await pagedIds(page, Object.keys(real.S3.dateRanges));
  const example = "a154f11c-d10e-46e2-b0cf-adfa95a7ec12";
  await key(page, "record-" + example).click();
  const detail = page.locator(".ws-explorer-detail");
  await detail.getByRole("heading", { name: "How this tool reads the record" }).waitFor();
  const data = await detail.getByRole("link", { name: "Evidence (JSON)" }).getAttribute("href");
  const evidence = JSON.parse(decodeURIComponent(data.slice(data.indexOf(",") + 1)));
  assert.ok(evidence.places.some(place => place.ref === real.S3.statementRefs[example]));
  assert.equal(evidence.people?.length ?? 0, 0);
  assert.match(JSON.stringify(evidence.originalFields), /118777149/);
  assert.match(JSON.stringify(evidence.originalFields), /118576291/);
  await screenshot(page, "s3-graz-evidence");
}

async function checkPrintYear(page, local, dataRoot) {
  const read = async file => JSON.parse(await fs.readFile(path.join(dataRoot, file), "utf8"));
  const catalogue = await read("workspace.json");
  const collections = {}, exactIds = [];
  let overlapping = 0;
  for (const collection of catalogue.collections.filter(row => row.typeCounts.print)) {
    collections[collection.id] = ["print"];
    for (const file of collection.index) {
      const { objects, encoding } = await read(file);
      for (const row of objects) {
        const [id, types, time] = encoding === "tuple-v1"
          ? [row[0], row[3], row[6]] : [row.id, row.types, row.time];
        if (!types.includes("print") || !["asserted", "confirmed"].includes(time?.status)) continue;
        if (time.start <= 1632 && 1632 <= time.end) overlapping++;
        if (time.start === 1632 && time.end === 1632) exactIds.push(id);
      }
    }
  }
  assert.equal(overlapping, 686);
  assert.equal(exactIds.length, 31);
  await page.goto(workUrl(local.url, "cube", { collections, scope: "full" }) + "&cubeFloor=types&cubeFrom=1632&cubeTo=1632");
  const type = page.getByLabel("Object type", { exact: true });
  await type.waitFor({ timeout: 90000 });
  await type.selectOption("print");
  assert.match(await type.locator("option:checked").innerText(), /Print \(686\)/);
  const period = page.getByLabel("Catalogue period");
  assert.equal(await period.locator("option").nth(1).innerText(), "1632, 31 objects");
  await period.selectOption({ index: 1 });
  await button(page, "Inspect selection").press("Enter");
  await page.getByRole("heading", { name: "Print (1632)", exact: true }).waitFor();
  const open = button(page, "View 31 objects");
  await open.press("Enter");
  await pagedIds(page, exactIds);
  await page.goBack();
  await open.waitFor();
  assert.equal(await open.evaluate(node => document.activeElement === node), true);
  assert.equal(await period.locator("option:checked").innerText(), "1632, 31 objects");
}

async function checkDraftGeography(page, local) {
  const mak = "mak-museum-fuer-angewandte-kunst-wien";
  for (const [view, name] of [["map", "Map"], ["cube", "Space-time cube"]]) {
    await page.goto(local.url + "/?view=collections");
    await key(page, "selection-albertina").check();
    await page.locator(".collection-view-coverage").filter({
      hasText: /^8,815 objects with an eligible place, 7,148 also with a date\.$/,
    }).waitFor({ timeout: 60000 });
    const target = nav(page, name);
    const href = await target.getAttribute("href");
    await target.press("Enter");
    const coverage = page.locator(".wg-coverage");
    await coverage.waitFor({ timeout: 60000 });
    assert.equal(page.url(), new URL(href, local.url).href);
    assert.equal(new URL(page.url()).searchParams.get("view"), view);
    const unknownRole = page.getByRole("checkbox", { name: "Unknown place role" });
    assert.equal(await unknownRole.isChecked(), true);
    const defaultCoverage = (view === "map" ? "8,815" : "7,148") + " of 137,747 objects shown";
    assert.equal(await coverage.innerText(), defaultCoverage);
    await unknownRole.uncheck();
    await coverage.waitFor({ timeout: 60000 });
    assert.equal(await unknownRole.isChecked(), false);
    assert.equal(await coverage.innerText(), "0 of 137,747 objects shown");
    await page.reload();
    await coverage.waitFor({ timeout: 60000 });
    assert.equal(await unknownRole.isChecked(), false);
    await unknownRole.check();
    await coverage.waitFor({ timeout: 60000 });
    assert.equal(await coverage.innerText(), defaultCoverage);

    await nav(page, "Collections").click();
    await key(page, "selection-albertina").uncheck();
    await key(page, "type-" + mak + "-book").check();
    await key(page, "connection-toggle").click();
    await key(page, "connection-kind").selectOption("place");
    await key(page, "connection-role").selectOption("current");
    await target.click();
    await coverage.waitFor({ timeout: 60000 });
    const work = JSON.parse(new URL(page.url()).searchParams.get("work"));
    assert.deepEqual(work.collections, { [mak]: ["book"] });
    assert.equal(work.placeRole, "current");
    assert.deepEqual(await page.getByRole("group", { name: "Place roles" }).locator("input:checked")
      .evaluateAll(inputs => inputs.map(input => input.dataset.geographyControl)), ["role-current"]);
    const expected = (view === "map" ? 18 : 16) + " of 18 objects shown";
    assert.equal(await coverage.innerText(), expected);
    await page.reload();
    await coverage.waitFor({ timeout: 60000 });
    assert.equal(await coverage.innerText(), expected);
  }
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
  assert.match(await countNode.innerText(), new RegExp("\\b" + count + "\\b"));
  assert.match(await countNode.innerText(), labelCount);

  await key(albertina, "field-albertina-date").waitFor();
  assert.deepEqual(local.requests.filter(item => item.path.startsWith("/data/")).map(item => item.path),
    ["/data/workspace.json"]);
  for (const width of [1280, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    const bounds = await page.locator(".collection-row").evaluateAll(cards =>
      cards.map(card => card.getBoundingClientRect().toJSON()));
    const columns = bounds.filter(card => card.top === bounds[0].top).length;
    const bottoms = new Map();
    for (const card of bounds) {
      if (bottoms.has(card.top)) assert.equal(card.bottom, bottoms.get(card.top));
      bottoms.set(card.top, card.bottom);
    }
    console.log(release, width, columns, "columns");
    assert.equal(columns, width === 1280 ? 3 : 4, "Desktop column count fits the viewport");
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  assert.equal(await page.locator(".collection-head p, .collection-pictogram").count(), 0);
  await checkQuantities(collection(page, "austrian-centre-for-digital-humanities"), { undetermined: 5 });
  if (release === "s3") {
    await checkQuantities(collection(page, "ooe-landes-kultur-gmbh"), { specimen: 184713 });
  }
  await screenshot(page, release + "-collections");
  if (release === "s3") {
    const dense = collection(page, "ooe-landes-kultur-gmbh");
    await dense.scrollIntoViewIfNeeded();
    await screenshot(page, "s3-collections-largest");
    await albertina.scrollIntoViewIfNeeded();
  }
  const expectedTypes = release === "s2"
    ? { drawing: 102, photo: 11, print: 42, undetermined: 145 }
    : { book: 33, drawing: 42128, painting: 6, photo: 5338, print: 19808, undetermined: 70434 };
  await checkQuantities(albertina, expectedTypes);
  const expectedDate = release === "s2" ? "261 / 300" : "117,772 / 137,747";
  const date = key(albertina, "field-albertina-date");
  assert.deepEqual(await albertina.locator(".collection-fields button > span:first-child").allTextContents(),
    ["Date", "Place", "Depicted place", "Person", "Catalogue type supplied"]);
  assert.equal(await albertina.locator(".collection-fields button").count(), 5);
  await page.setViewportSize({ width: 360, height: 740 });
  assert.equal(await albertina.locator(".collection-fields").evaluate(list => list.scrollWidth <= list.clientWidth), true);
  if (release === "s3") {
    await albertina.scrollIntoViewIfNeeded();
    await screenshot(page, "s3-collections-360");
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  assert.equal(await date.locator(".collection-field-value").innerText(), release === "s2" ? "87%" : "85%");
  assert.ok((await key(albertina, "field-albertina-date").getAttribute("aria-label")).includes(expectedDate));
  const recordedRow = albertina.locator(".collection-fields li").filter({ has: key(page, "field-albertina-objectType") });
  await recordedRow.getByRole("button", { name: /Catalogue type supplied/ }).waitFor();
  await recordedRow.getByText("100%", { exact: true }).waitFor();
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
  await page.goto(local.url + "/?view=collections");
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
  const explorerStatus = page.locator(".ws-search-status");
  await explorerStatus.waitFor({ timeout: 60000 });
  assert.ok((await explorerStatus.innerText()).includes(largest.count.toLocaleString("en")));
  const commitMs = Math.round(performance.now() - start);
  const commitResources = local.requests.slice(commitStart);
  assert.equal(commitResources.filter(item => largest.index.includes(item.path.slice(6))).length, 0,
    "Committing a prepared selection reuses its index");
  const search = page.getByRole("combobox", { name: "Search these objects" });
  const terminalSearchStatus = page.locator(".ws-search-status").filter({ hasText: /^(?:[\d,]+ results?|No results)/ });
  const explorerSearch = [];
  for (const query of ["a", "al", "", "a"]) {
    await search.fill(query);
    const start = performance.now();
    await button(page, "Find").click();
    const status = query ? terminalSearchStatus : explorerStatus.filter({ hasText: new RegExp("^" + largest.count.toLocaleString("en")) });
    await status.waitFor({ timeout: 60000 });
    explorerSearch.push({ query, milliseconds: Math.round(performance.now() - start), result: await status.innerText() });
  }
  assert.equal(explorerSearch[0].result, explorerSearch[3].result);
  assert.equal(explorerSearch[2].result, `${largest.count.toLocaleString("en")} results`);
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

async function checkRoleSelection(page, local) {
  const index = JSON.parse(await fs.readFile(path.join(output, "fixture", "A-index.json"), "utf8"));
  const [first, second] = index.objects;
  second.time = first.time;
  second.places = [{ ...first.places[0], role: "creation" }];
  await page.route("**/data/A-index.json", route => route.fulfill({ json: index }));
  for (const view of ["map", "cube"]) {
    await page.goto(local.url + "/?view=" + view);
    await button(page, "Choose collections").waitFor();
    assert.equal(await page.locator(".wg-summary").count(), 0, "Empty working set has one recovery prompt");
    await page.goto(workUrl(local.url, view, { collections: { A: ["photo"] } })
      + "&geoRole=depicted&geoRole=creation");
    const canvas = page.locator(".wg-scene canvas");
    const swatch = page.locator(".wg-role-legend label").filter({ hasText: "Depicted place" }).locator(".wg-swatch");
    const color = await swatch.evaluate(node => getComputedStyle(node).backgroundColor.match(/\d+/g).map(Number));
    const point = await page.waitForFunction(rgb => {
      const canvas = document.querySelector(".wg-scene canvas");
      const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
      const pixels = [];
      for (let i = 0; i < data.length; i += 4) {
        if (data[i] === rgb[0] && data[i + 1] === rgb[1] && data[i + 2] === rgb[2]) pixels.push(i / 4);
      }
      if (!pixels.length) return null;
      const p = pixels[Math.floor(pixels.length / 2)];
      const box = canvas.getBoundingClientRect();
      return { x: (p % canvas.width + 0.5) * box.width / canvas.width,
        y: (Math.floor(p / canvas.width) + 0.5) * box.height / canvas.height };
    }, color);
    await canvas.click({ position: await point.jsonValue() });
    const focus = page.locator(".wg-focus");
    await focus.getByRole("heading", { name: "A1", exact: true }).waitFor();
    await button(focus, "View object").click();
    await ids(page, ["A1"]);
    await page.goBack();
    await focus.getByRole("heading", { name: "A1", exact: true }).waitFor();
    await button(focus, "All objects in Graz").click();
    await focus.getByText("2 objects", { exact: true }).waitFor();
  }
}

async function checkCubeZoomPreviews(page, local) {
  const { buildVersion, objects: [template] } = JSON.parse(
    await fs.readFile(path.join(output, "fixture", "A-index.json"), "utf8"));
  const objects = Array.from({ length: 320 }, (_, i) => {
    const place = Math.floor(i / 20);
    const year = 1900 + i % 20;
    return { ...template, id: "A" + i, title: "Test photograph " + i,
      places: [{ ...template.places[0], id: "city" + place, label: "City " + place,
        lat: 46 + Math.floor(place / 4) * 1.4, lon: 9 + (place % 4) * 3 }],
      time: { ...template.time, start: year, end: year, raw: String(year) } };
  });
  let detailReads = 0;
  const catalog = JSON.parse(await fs.readFile(path.join(output, "fixture", "workspace.json"), "utf8"));
  const collection = catalog.collections.find(row => row.id === "A");
  collection.count = objects.length;
  collection.typeCounts = { photo: objects.length };
  await page.route("**/data/workspace.json", route => route.fulfill({ json: catalog }));
  await page.route("**/data/A-index.json", route => route.fulfill({ json: { buildVersion, objects } }));
  await page.route("**/data/A-detail.json", route => {
    detailReads++;
    return route.fulfill({ json: { buildVersion, objects: Object.fromEntries(objects.map(row => [
      row.id, { ...row, sourceUrl: "https://museum.test/object/" + row.id, attribution: "Test museum",
        image: { url: "https://museum.test/image/" + row.id, rightsUrl: "https://creativecommons.org/publicdomain/zero/1.0/" } },
    ])) } });
  });
  await page.route("https://museum.test/image/*", route => route.fulfill({ contentType: "image/svg+xml",
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="72" height="48"><rect width="72" height="48"/></svg>' }));
  await page.goto(workUrl(local.url, "cube", { collections: { A: null } }));
  const scene = page.locator(".wg-scene");
  await page.locator('.wg-scene[data-time-resolution="decades"]').waitFor();
  const coverage = await page.locator(".wg-coverage").innerText();
  assert.equal(detailReads, 0, "Entering the overview loads no image detail packs");
  await scene.press("PageDown");
  const tooltip = page.getByRole("tooltip").filter({ hasText: /City/ });
  await tooltip.waitFor();
  assert.match(await tooltip.innerText(), /10 objects/);
  await scene.press("Escape");
  const zoomIn = button(page, "Zoom in");
  for (let i = 0; i < 4; i++) await zoomIn.click();
  await page.locator('.wg-scene[data-time-resolution="catalogue"]').waitFor();
  const thumbnails = scene.locator(".wg-cube-thumb:not([hidden]) img");
  await thumbnails.first().waitFor();
  assert.equal(await page.locator(".wg-coverage").innerText(), coverage);
  await scene.press("PageDown");
  await tooltip.locator("img").waitFor();
  assert.equal(await tooltip.locator("img").evaluate(img => img.complete && img.naturalWidth > 0), true);
  await scene.press("Escape");
  const tile = thumbnails.first();
  const sample = new URL(await tile.getAttribute("src")).pathname.split("/").pop();
  const box = await tile.boundingBox();
  await page.mouse.click(box.x + 3, box.y + 3);
  const focus = page.locator(".wg-focus");
  await focus.getByRole("heading", { name: "Test photograph " + sample.slice(1), exact: true }).waitFor();
  await button(focus, "Close").click();
  for (let i = 0; i < 4; i++) await button(page, "Zoom out").click();
  await page.locator('.wg-scene[data-time-resolution="decades"]').waitFor();
  await thumbnails.first().waitFor({ state: "hidden" });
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
    await desktop(browser, path.join(output, "fixture"), checkRoleSelection);
    await desktop(browser, path.join(output, "fixture"), checkCubeZoomPreviews);
    const [s2, s3] = process.argv.slice(2);
    if (s2) {
      await desktop(browser, s2, checkS2);
      console.log("Desktop workbench acceptance passed for the real S2 photography and Vienna pairs.");
    }
    if (s3) {
      await desktop(browser, s3, (page, local) => checkPrintYear(page, local, s3));
      console.log("The 1632 print group opens all 31 exact catalogue IDs among 686 overlapping records.");
      await desktop(browser, s3, checkDraftGeography);
      console.log("Collections drafts open directly in Map and Cube for Albertina and MAK books.");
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
