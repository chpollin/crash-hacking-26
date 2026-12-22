// Offline keyboard smoke against the generated S2 site. See knowledge/testing.md.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
const screenshots = path.resolve(site, "../data/site/qa");
const origin = "http://s2.test";
const readJson = async (file) => JSON.parse(await fs.readFile(path.join(site, file), "utf8"));

// Serve the checkout directly through the browser's request handler, including on reload.
async function localAsset(route) {
  const url = new URL(route.request().url());
  if (url.origin !== origin) return route.abort();
  const file = path.resolve(site, "." + decodeURIComponent(url.pathname === "/" ? "/index.html" : url.pathname));
  if (!file.startsWith(site + path.sep)) return route.abort();
  try {
    await route.fulfill({ path: file });
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    await route.fulfill({ status: 404, body: "Missing site asset" });
  }
}

async function recordIds(bins) {
  const files = await Promise.all(bins.map((bin) => readJson(`data/bins/${bin.id}.json`)));
  // These historical selections use the default layers. A later export can add
  // model or text-derived placements to the same bin without changing the selection.
  const defaultOrigins = new Set(["institution", "authority", "rule-link"]);
  return files.flatMap((file) => file.records)
    .filter((record) => defaultOrigins.has(record.placement.originKey ?? record.placement.origin))
    .map((record) => record.id).sort();
}

async function openMark(page, query, label, beforeOpen) {
  await page.goto(`${origin}/?${query}`);
  const scene = page.locator(".scene");
  const live = page.locator(".scene-wrap [aria-live]");
  // The first draw follows mounting and sizing. PageDown announces when marks are ready.
  await scene.focus();
  await page.waitForFunction(() => document.querySelector(".scene canvas, canvas.scene")?.width > 0);
  const deadline = Date.now() + 10000;
  let announcement;
  do {
    await scene.press("PageDown");
    announcement = await live.textContent();
  } while (!announcement.startsWith("Marker ") && Date.now() < deadline);
  const total = Number(announcement.match(/^Marker \d+ of (\d+)/)?.[1]);
  assert.ok(total > 0, `No keyboard markers for ${query}: ${announcement}`);
  for (let index = 0; index < total; index++) {
    if (label.test(announcement)) {
      if (beforeOpen) await beforeOpen();
      await scene.press("Enter");
      return;
    }
    await scene.press("PageDown");
    announcement = await live.textContent();
  }
  assert.fail(`Could not reach ${label} among ${total} markers for ${query}`);
}

async function shot(page, name) {
  await page.screenshot({ path: path.join(screenshots, `${page.viewportSize().width}-${name}.png`) });
}

async function checkPartialRecovery(page, expected) {
  const shard = "**/gnd-4009130-2-1880.json";
  let missing = true;
  await page.route(shard, route => missing ? route.fulfill({ status: 404, body: "" }) : localAsset(route));
  try {
    await page.goto(origin + "/?view=map&window=12.77,48.13,12.89,48.21&open=in%3Agnd-4009130-2");
    const drawer = page.locator("#drawer");
    const retry = drawer.getByRole("button", { name: "Retry" });
    await retry.waitFor();
    assert.match(await drawer.getByRole("status").innerText(), /Some record files could not be loaded/);
    const surviving = drawer.locator(".rec-card");
    assert.equal(await surviving.count(), 1);
    assert.ok(expected.includes((await surviving.first().getAttribute("id")).slice(4)));
    const selection = page.url();
    missing = false;
    await retry.press("Enter");
    await retry.waitFor({ state: "detached" });
    await checkDrawer(page, expected);
    await page.waitForFunction(() => document.activeElement?.getAttribute("aria-label") === "Close records");
    assert.equal(page.url(), selection);
  } finally {
    await page.unroute(shard);
  }
}

async function checkTime(page) {
  await page.goto(origin + "/?ansicht=karte");
  const filters = page.locator("#auswahl");
  const from = filters.getByRole("spinbutton", { name: "From", exact: true });
  const to = filters.getByRole("spinbutton", { name: "To", exact: true });
  async function showTime() {
    await filters.waitFor({ state: "attached" });
    if (!(await filters.locator("summary:visible").count())) {
      await page.getByRole("button", { name: "Open filters", exact: true }).filter({ visible: true }).click();
    }
    if (!(await from.isVisible())) await filters.locator("summary").filter({ hasText: /^Time$/ }).click();
  }
  await showTime();
  assert.equal(await page.locator(".time-plot").count(), 1);
  assert.equal(await filters.locator(".time-plot canvas").count(), 1);
  await from.focus();
  await page.keyboard.type("1900");
  await from.press("Tab");
  await to.focus();
  await page.keyboard.type("1910");
  await to.press("Tab");
  const start = filters.getByRole("slider", { name: "Start year" });
  const end = filters.getByRole("slider", { name: "End year" });
  await start.press("ArrowRight");
  await end.press("ArrowLeft");
  await page.waitForURL(url => url.searchParams.get("from") === "1901" && url.searchParams.get("to") === "1909");
  await page.reload();
  await showTime();
  assert.equal(await from.inputValue(), "1901");
  assert.equal(await to.inputValue(), "1909");
  assert.equal(await start.getAttribute("aria-valuenow"), "1901");
  assert.equal(await end.getAttribute("aria-valuenow"), "1909");
  await shot(page, "time");
  const grip = await start.boundingBox();
  const x = grip.x + grip.width / 2;
  const y = grip.y + grip.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x - 20, y, { steps: 5 });
  await page.mouse.up();
  await page.waitForURL(url => Number(url.searchParams.get("from")) < 1901 && url.searchParams.get("to") === "1909");
  assert.equal(await from.inputValue(), new URL(page.url()).searchParams.get("from"));
}

async function checkDrawer(page, expected) {
  const cards = page.locator("#drawer .rec-card");
  await cards.first().waitFor({ state: "attached" });
  const actual = await cards.evaluateAll((items) => items.map((item) => item.id.slice("rec-".length)).sort());
  assert.deepEqual(actual, expected);
}

async function checkExplore(page, expected, objectTypes) {
  const oldQuery = "view=list&from=1900&to=1909&bin=gnd-4800774-2-1900&year=1901&window=15.15,48.17,15.28,48.26";
  await page.goto(origin + "/?" + oldQuery);
  await page.waitForURL(url => url.searchParams.get("view") === "explore");
  const old = new URLSearchParams(oldQuery);
  const canonical = new URL(page.url()).searchParams;
  for (const key of ["from", "to", "bin", "year", "window"]) assert.equal(canonical.get(key), old.get(key));
  await checkDrawer(page, expected);
  await page.reload();
  await checkDrawer(page, expected);

  const requests = [];
  const track = request => {
    const path = new URL(request.url()).pathname;
    if (/^\/data\/(bins|explore-records)\//.test(path)) requests.push(path);
  };
  page.on("request", track);
  try {
    await page.goto(origin + "/?ansicht=explore");
    const groups = page.locator(".explore-groups button[data-key]");
    const records = page.locator(".explore-records button");
    const next = page.locator(".explore-pages:visible").getByRole("button", { name: "Next" });
    await groups.first().waitFor();
    assert.ok(await groups.count() > 12, "The collection timeline includes the full filtered overview");
    assert.equal(await page.locator(".atlas-grid button[tabindex='0']").count(), 1);
    assert.equal(await records.count(), 0);
    const source = await readJson("data/bins/gnd-4800774-2-1900.json");
    const collection = source.records[0].provider;
    const row = page.locator(`.atlas-grid tr:has(button[data-key="${collection}"])`);
    const cell = row.locator('button[data-interval^="1900-"]');
    const interval = await cell.getAttribute("data-interval");
    const label = await cell.getAttribute("aria-label");
    await shot(page, "explore-overview");
    await row.locator(".atlas-collection").press("ArrowRight");
    assert.equal(await page.locator(".atlas-grid button:focus").getAttribute("data-interval"), "before-1400");
    await cell.click();
    await page.waitForURL(url => url.searchParams.get("interval") === interval);
    assert.equal(new URL(page.url()).searchParams.get("period"), null);
    await page.reload();
    await groups.filter({ hasText: "1900–1909" }).waitFor();
    assert.ok((await page.locator(".explore-status:visible").first().textContent()).endsWith(label.split(", ").at(-1)));
    await shot(page, "explore-interval");
    await page.getByRole("button", { name: "Collections", exact: true }).click();
    await page.waitForURL(url => !url.searchParams.has("collection"));
    assert.equal(await page.locator(".atlas-grid button:focus").getAttribute("data-interval"), interval);
    async function selectGroup(key, parameter) {
      const button = groups.and(page.locator('[data-key="' + key + '"]'));
      while (!(await button.count())) {
        assert.ok(await next.isVisible() && await next.isEnabled(), "Missing Explore group " + key);
        await next.click();
      }
      await button.press("Enter");
      await page.waitForURL(url => url.searchParams.get(parameter) === key);
    }
    await selectGroup(collection, "collection");
    await selectGroup("1900", "period");
    assert.deepEqual(requests, [], "Collection, decade and place counts must not load record files");
    await selectGroup("gnd-4800774-2", "cluster");
    await records.first().waitFor();
    await page.waitForURL(url => url.searchParams.get("cluster") === "gnd-4800774-2");
    assert.equal(new URL(page.url()).searchParams.get("collection"), collection);
    assert.deepEqual([...new Set(requests)], ["/data/bins/gnd-4800774-2-1900.json"]);
    const traversed = [];
    while (true) {
      const ids = await records.evaluateAll(items => items.map(button => button.dataset.key));
      assert.ok(ids.length > 0 && ids.length <= 25);
      traversed.push(...ids);
      if (!(await next.isEnabled())) break;
      await next.click();
    }
    assert.deepEqual(traversed.sort(), expected);
    await page.reload();
    await records.first().waitFor();
    await records.first().click();
    await page.locator("#drawer .rec-card.is-target .rec-body").waitFor();
    await shot(page, "explore-record");

    await page.goto(origin + "/?view=without-place");
    requests.length = 0;
    await page.waitForURL(url => url.searchParams.get("view") === "explore" && url.searchParams.get("part") === "without-place");
    await selectGroup(await groups.first().getAttribute("data-key"), "collection");
    await selectGroup(await groups.first().getAttribute("data-key"), "period");
    assert.deepEqual(requests, []);
    await selectGroup("unplaced", "cluster");
    const entries = page.locator(".explore-records summary");
    await entries.first().waitFor();
    assert.ok(await entries.count() <= 25);
    assert.equal(requests.length, 1);
    assert.match(requests[0], /^\/data\/explore-records\//);
    const id = await entries.first().getAttribute("data-key");
    await entries.first().press("Enter");
    await page.waitForURL(url => url.searchParams.get("record") === id);
    await page.reload();
    const expanded = page.locator(".explore-records details[open]");
    await expanded.getByRole("link", { name: /^Kulturpool:/ }).waitFor();
    assert.equal(await expanded.locator("summary").getAttribute("data-key"), id);
    if (objectTypes) assert.match(await expanded.locator(".rec-object-type").innerText(), /EDM type (IMAGE|TEXT)/);
  } finally {
    page.off("request", track);
  }
}

async function checkCoincidentCubeRecords(page, expected) {
  const query = "view=cube&from=1900&to=1909&window=15.15,48.17,15.28,48.26";
  const label = /Klein-Pöchlarn, 1901–2000.*292 records.*Matched by name, unverified/;
  // Locate the actual painted mark so the test can exercise mouse and touch picking.
  await page.addInitScript(() => {
    const prototype = CanvasRenderingContext2D.prototype;
    const { arc, beginPath, clearRect, fill } = prototype;
    prototype.clearRect = function (...args) {
      if (this.canvas.parentElement?.matches(".scene")) window.cubeMarkCenters = [];
      return clearRect.apply(this, args);
    };
    prototype.beginPath = function (...args) {
      this.testCircle = null;
      return beginPath.apply(this, args);
    };
    prototype.arc = function (x, y, radius, ...args) {
      this.testCircle = { x, y, radius };
      return arc.call(this, x, y, radius, ...args);
    };
    prototype.fill = function (...args) {
      const centers = window.cubeMarkCenters;
      if (this.testCircle && this.fillStyle === getComputedStyle(document.documentElement).getPropertyValue("--ink").trim()
          && this.canvas.parentElement?.matches(".scene") && centers) centers.push(this.testCircle);
      return fill.apply(this, args);
    };
  });
  await openMark(page, query, label, async () => {
    assert.match(await page.locator(".scene-wrap [aria-live]").textContent(), /^Marker 1 of /);
    await shot(page, "cube-melk-focus");
  });
  const selected = (url) => url.searchParams.get("bin") === "gnd-4800774-2-1900" && url.searchParams.get("year") === "1901";
  await page.waitForURL(selected);
  await checkDrawer(page, expected);
  const heading = page.locator("#records-title");
  assert.match(await heading.innerText(), /Klein-Pöchlarn/);
  assert.equal(await page.locator("#drawer .rec-meta").innerText(), "292 records, 1901–2000");
  await shot(page, "cube-melk-results");
  const firstRow = page.locator("#drawer .rec-toggle").first();
  await firstRow.click();
  await page.locator("#drawer .rec-body").getByText("Schaubetrieb Ofenkachelmanufaktur Erndt", { exact: true }).waitFor();
  await firstRow.click();
  await page.reload();
  await checkDrawer(page, expected);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => document.activeElement === document.querySelector(".scene"));
  await page.waitForURL(url => !url.searchParams.has("bin"));
  // The local basemap credit takes space from the canvas when its data arrives.
  await page.getByRole("link", { name: /OpenStreetMap contributors/ }).waitFor({ state: "visible" });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForFunction(() => {
    const scene = document.querySelector(".scene");
    return Math.floor(scene.getBoundingClientRect().height) === parseFloat(scene.querySelector("canvas").style.height);
  });
  await shot(page, "cube-melk");
  const centers = await page.evaluate(() => {
    const { left, top } = document.querySelector(".scene canvas").getBoundingClientRect();
    const largest = Math.max(...window.cubeMarkCenters.map(mark => mark.radius));
    return window.cubeMarkCenters.filter(mark => mark.radius === largest).map(({ x, y }) => ({ x: left + x, y: top + y }));
  });
  assert.equal(centers.length, 1, "The largest circle should be the shared place and year for the 292 records");
  const [{ x, y }] = centers;
  if (page.viewportSize().width < 500) await page.touchscreen.tap(x, y);
  else await page.mouse.click(x, y);
  await page.waitForURL(selected);
  await checkDrawer(page, expected);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Horizontal page scroll in the cube");
  const narrowed = new URL(page.url());
  narrowed.searchParams.set("from", "1902");
  await page.goto(narrowed.href);
  await page.locator("#drawer").getByText("No records match this selection.").waitFor({ state: "visible" });
  await shot(page, "cube-melk-empty");
}

async function checkSearch(page) {
  await page.goto(origin + "/?ansicht=karte");
  const trigger = page.getByRole("button", { name: "Search places", exact: true });
  const places = page.getByRole("combobox", { name: "Search places" });
  await trigger.waitFor({ state: "visible" });
  assert.ok(!(await places.isVisible()), "Place input should start folded");
  const closed = await trigger.boundingBox();
  assert.ok(closed.width < 65, "Closed search must use a single icon");
  const scene = page.locator(".scene");
  const before = await scene.boundingBox();
  await trigger.click();
  await places.fill("Wien");
  const options = page.getByRole("option");
  await options.first().waitFor();
  assert.ok((await options.count()) > 1);
  assert.equal(await options.first().locator(".autocomplete-main > span").first().textContent(), "Wien");
  const popup = await page.getByRole("listbox").boundingBox();
  assert.ok(popup.x >= 0 && popup.x + popup.width <= page.viewportSize().width + 1);
  assert.ok(popup.y + popup.height <= page.viewportSize().height + 1);
  assert.equal((await scene.boundingBox()).height, before.height, "Search dropdown changed map footprint");
  await shot(page, "autocomplete");
  await places.press("Escape");
  assert.ok(!(await places.isVisible()));
  assert.ok(await trigger.evaluate(el => el === document.activeElement));
  await trigger.click();
  await places.fill("Vienna");
  await places.press("ArrowDown");
  await places.press("Enter");
  await page.waitForURL(url => url.searchParams.get("place") === "gnd-4066009-6");
  const placeChip = page.locator('#auswahl [data-key="ort"]');
  const focusAfterSearch = page.viewportSize().width < 500 ? trigger : placeChip;
  assert.ok(await focusAfterSearch.evaluate(el => el === document.activeElement), "Search must return focus to a visible control");
  await trigger.click();
  await places.fill("Burghausen");
  await options.first().click();
  await page.waitForURL(url => url.searchParams.get("place") === "gnd-4009130-2");
  await page.goto(origin + "/?ansicht=karte");
  const filters = page.locator("#auswahl");
  await filters.waitFor({ state: "attached" });
  if (!(await filters.locator("summary:visible").count())) {
    await page.getByRole("button", { name: "Open filters", exact: true }).filter({ visible: true }).click();
  }
  const count = filters.locator(".count-line");
  await count.waitFor({ state: "visible" });
  const initialCount = await count.textContent();
  assert.match(initialCount, /[\d,]+ of [\d,]+ records/);
  assert.equal(await page.locator(".scene-wrap .map-outside:visible").count(), 0);
  const countDetails = filters.locator(".filter-count");
  const outside = countDetails.getByText(/^Records outside this map/);
  assert.ok(!(await outside.isVisible()));
  await count.click();
  await outside.waitFor({ state: "visible" });
  await count.click();
  assert.ok(!(await outside.isVisible()));
  const source = filters.getByRole("group", { name: "Place source" });
  const boxes = source.getByRole("checkbox");
  const checks = () => boxes.evaluateAll(items => items.map(el => el.checked));
  const initialChecks = await checks();
  // The view rewrites an old address with a delay.
  await page.waitForURL(url => url.searchParams.has("view"));
  const initialUrl = page.url();
  const rows = ["Authority link", "Matched by name", "Found in text", "Model suggestion"];
  assert.equal(await boxes.count(), rows.length);
  assert.deepEqual(initialChecks, [true, true, false, false]);
  assert.deepEqual(await source.locator("p:visible").allTextContents(), ["Larger marks show more records."]);
  assert.equal(await filters.getByRole("button", { name: "How to read the marks" }).count(), 0);
  await shot(page, "source-filters");
  for (const [i, name] of rows.entries()) {
    const row = source.locator("label").nth(i);
    const box = boxes.nth(i);
    assert.equal(await row.locator(".opt-name").textContent(), name);
    assert.equal(await row.locator("svg.glyph").count(), 0, "Source filters use neutral labels and counts");
    assert.ok(await box.getAttribute("aria-description"));
    assert.match(await row.locator(".n").textContent(), /\d/);
    const activate = () => page.viewportSize().width < 500 ? row.tap() : box.press("Space");
    await activate();
    await page.waitForURL(url => url.searchParams.has("origin"));
    assert.equal(await box.isChecked(), !initialChecks[i]);
    await activate();
    await page.waitForURL(initialUrl);
    assert.deepEqual(await checks(), initialChecks);
    await page.waitForFunction(value => document.querySelector(".filter-count .count-line").textContent === value, initialCount);
  }
  const collections = filters.getByRole("combobox", { name: "Search collections" });
  assert.ok(!(await collections.isVisible()));
  assert.equal(await filters.getByRole("option").count(), 0);
  await filters.locator("summary").filter({ hasText: /^Collection$/ }).click();
  await collections.fill("Albertina");
  await options.first().click();
  await page.waitForURL(url => url.searchParams.get("provider") === "albertina");
  await collections.fill("Graz Museum");
  await collections.press("ArrowDown");
  await collections.press("Enter");
  await page.waitForURL(url => ["albertina", "graz-museum"].every(id => url.searchParams.get("provider")?.split(",").includes(id)));
  await shot(page, "collections");
  await collections.press("Escape");
  assert.equal(await filters.getByRole("option").count(), 0);
}

async function checkObjectTypes(page, file) {
  let requests = 0;
  page.on("request", request => {
    if (file && new URL(request.url()).pathname.endsWith(`/${file}`)) requests++;
  });
  const url = origin + "/?ansicht=karte";
  await page.goto(url);
  const filters = page.locator("#auswahl");
  await filters.waitFor({ state: "attached" });
  const facet = filters.locator('[data-group="object-type"]');
  if (!file) {
    assert.equal(await facet.count(), 0);
    return;
  }
  assert.equal(requests, 0, "The default view does not fetch the type index");
  const toggle = page.getByRole("button", { name: "Open filters", exact: true }).filter({ visible: true });
  if (await toggle.count()) await toggle.click();
  await facet.locator("summary").click();
  const image = facet.getByRole("checkbox", { name: /^IMAGE,/ });
  const words = facet.getByRole("checkbox", { name: /^TEXT,/ });
  await image.waitFor();
  assert.ok(await words.isVisible());
  assert.equal(requests, 1);
  const recordCount = () => filters.locator(".count-line").innerText();
  const unfiltered = await recordCount();
  await image.press("Space");
  await page.waitForURL(address => address.searchParams.get("edm-type") === "IMAGE");
  assert.notEqual(await recordCount(), unfiltered);

  const search = facet.getByRole("combobox", { name: "Search catalogue type terms" });
  const exact = "Andachtsbild, kleines";
  await search.fill(exact);
  const option = facet.getByRole("option").filter({ has: page.getByText(exact, { exact: true }) });
  await option.waitFor();
  if (page.viewportSize().width < 500) await option.tap();
  else {
    await search.press("ArrowDown");
    await search.press("Enter");
  }
  await page.waitForURL(address => address.searchParams.get("object-type") === exact);
  assert.ok(!(await image.isChecked()));
  await shot(page, "object-type");
  await page.reload();
  await filters.waitFor({ state: "attached" });
  if (await toggle.count()) await toggle.click();
  const chip = filters.locator('[data-key="object-type"]');
  await chip.waitFor();
  assert.match(await chip.innerText(), /Andachtsbild, kleines/);
  await chip.press("Enter");
  await page.waitForURL(address => !address.searchParams.has("object-type"));
  await facet.locator("summary").click();
  const missing = facet.getByRole("checkbox", { name: /^No catalogue type term,/ });
  await missing.waitFor();
  await missing.press("Space");
  await page.waitForURL(address => address.searchParams.get("missing-type") === "1");

  // A bookmarked type must never briefly show unfiltered results on a failed read.
  const sidecar = origin + "/data/" + file;
  await page.route(sidecar, route => route.fulfill({ status: 503, body: "" }));
  await page.reload();
  const recovery = page.locator("#stage-wrap .stage-note").filter({ hasText: "Object types could not be loaded." });
  await recovery.waitFor();
  assert.ok(await page.locator("#view").isHidden());
  assert.ok(await page.locator(".filter-count").isHidden());
  await page.unroute(sidecar);
  if (page.viewportSize().width < 500) {
    await toggle.click();
    const summary = facet.locator("summary");
    await summary.click();
    await facet.getByRole("button", { name: "Retry", exact: true }).press("Enter");
    await missing.waitFor();
    assert.equal(await missing.isChecked(), true);
    assert.ok(await summary.evaluate(element => element === document.activeElement));
  } else {
    await recovery.getByRole("button", { name: "Retry" }).click();
  }
  await recovery.waitFor({ state: "hidden" });
  await page.locator("#view").waitFor();
  assert.equal(new URL(page.url()).searchParams.get("missing-type"), "1");
}

async function checkViewport(browser, viewport, melk, burghausen, objectTypes) {
  const page = await browser.newPage({ viewport, hasTouch: viewport.width < 500, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.stack));
  page.setDefaultTimeout(10000);
  try {
    await page.route("**/*", localAsset);
    await checkExplore(page, melk, objectTypes);
    await openMark(page, "ansicht=wuerfel", /Melk.*1900/i);
    if (viewport.width < 500) {
      const tabs = await page.locator("#views button").evaluateAll((buttons) => buttons.map((button) => {
        const { top, left, right } = button.getBoundingClientRect();
        return { top, left, right };
      }));
      assert.equal(tabs.length, 3);
      assert.ok(tabs.every((tab) => Math.abs(tab.top - tabs[0].top) <= 1 && tab.left >= 0 && tab.right <= viewport.width + 1),
        "All three views must fit in one navigation row at this phone width");
    }
    await checkDrawer(page, melk);
    await page.waitForURL((url) => url.searchParams.get("open") === "wikidata-Q261942" && url.searchParams.get("decade") === "1900");
    await page.reload();
    await checkDrawer(page, melk);
    await checkCoincidentCubeRecords(page, melk);

    const scene = page.locator(".scene");
    let closed;
    await openMark(page, "view=map&window=12.77,48.13,12.89,48.21", /Burghausen/i, async () => {
      closed = await scene.boundingBox();
      await shot(page, "map");
    });
    await checkDrawer(page, burghausen);
    const open = await scene.boundingBox();
    const drawer = await page.locator("#drawer").boundingBox();
    assert.ok(Math.abs(closed.width - open.width) <= 1, "Opening results changed map width");
    assert.ok(open.height < closed.height, "Results did not take vertical space");
    assert.ok(open.y >= 0 && open.height > 100 && open.y + open.height <= drawer.y + 1, "Map must remain visible above results");
    const row = page.locator("#drawer .rec-card").first();
    const rowBox = await row.boundingBox();
    assert.ok(rowBox.y + rowBox.height <= viewport.height, "First result must fit alongside the map");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Horizontal page scroll");
    const credit = page.getByRole("link", { name: /OpenStreetMap contributors/ });
    await credit.waitFor({ state: "visible" });
    assert.equal(await credit.getAttribute("href"), "https://www.openstreetmap.org/copyright");
    await page.locator("#cube-tip").waitFor({ state: "hidden" });
    await shot(page, "results");
    const toggle = row.locator(".rec-toggle");
    assert.equal(await toggle.getAttribute("aria-expanded"), "false");
    await toggle.press("Enter");
    await row.locator(".rec-chain ol li").first().waitFor({ state: "visible" });
    assert.equal(await toggle.getAttribute("aria-expanded"), "true");
    assert.ok(await row.getByRole("link", { name: /^Kulturpool:/ }).isVisible());
    if (objectTypes) assert.match(await row.locator(".rec-object-type").innerText(), /EDM type (IMAGE|TEXT)/);
    await shot(page, "provenance");
    await toggle.press("Enter");
    await row.locator(".rec-chain").waitFor({ state: "hidden" });
    assert.equal(await toggle.getAttribute("aria-expanded"), "false");
    const oldWindow = new URL(page.url()).searchParams.get("window");
    await scene.press("=");
    await page.waitForURL(url => url.searchParams.get("window") !== oldWindow);
    await checkDrawer(page, burghausen);
    await credit.waitFor({ state: "visible" });
    await shot(page, "zoom");
    await page.keyboard.press("Escape");
    await page.locator("#drawer").waitFor({ state: "hidden" });
    await page.waitForFunction(() => document.activeElement === document.querySelector(".scene"));
    assert.ok(Math.abs((await scene.boundingBox()).height - closed.height) <= 1, "Closing results did not restore map height");
    console.log(`Map ${closed.width}x${closed.height} closed, ${open.width}x${open.height} open, results at y=${drawer.y}`);
    await checkSearch(page);
    await checkPartialRecovery(page, burghausen);
    await checkTime(page);
    await checkObjectTypes(page, objectTypes);
    console.log(`${viewport.width}×${viewport.height}: Melk ${melk.length} IDs before/after reload, Burghausen ${burghausen.length} IDs, Escape focus restored`);
  } finally {
    await page.close();
    assert.deepEqual(errors, [], "Uncaught browser errors");
  }
}

async function main() {
  const data = await readJson("data/bins.json");
  const melk = await recordIds(data.bins.filter((b) => b.y0 === 1900 && data.places[b.place].within?.includes("wikidata-Q261942")));
  const burghausen = await recordIds(data.bins.filter((b) => b.place === "gnd-4009130-2"));
  assert.equal(melk.length, 292, "Expected the S2 Melk 1900–1909 records");
  assert.equal(burghausen.length, 5, "Expected the S2 Burghausen records");
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    await fs.mkdir(screenshots, { recursive: true });
    for (const viewport of [{ width: 1280, height: 800 }, { width: 360, height: 740 }]) {
      await checkViewport(browser, viewport, melk, burghausen, data.meta.objectTypes);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
