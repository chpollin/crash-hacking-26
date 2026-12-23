// Usage: node tests/site/search-browser.cjs [S2-data] [S3-data]
//        node tests/site/search-browser.cjs http://127.0.0.1:8844
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
const output = process.env.CRASH_SEARCH_SHOTS || path.resolve(site, "../data/site/qa/search-desktop");
const query = "Karl der Große";
const workingCollection = "austrian-centre-for-digital-humanities";
const albertinaPrints = [
  "a63cb06f-be50-4e88-baee-6d356c004c6d",
  "02d4d688-b168-415f-ac3c-76f72d5d0a4b",
  "bec996ed-f919-4b21-b9d4-c0ab7bc8d936",
  "cd5d95eb-9279-4a27-86e5-6a758acfc4b8",
  "45d0bc37-f44c-4693-9704-32f72c73b9fb",
  "efba3a6e-3f91-4bcd-8814-c747d31c77e2",
  "4ac33d42-a948-45bd-870f-9a13abbdb338",
];

const queryInput = page => page.locator("#ws-search-query");
const rows = page => page.locator(".ws-search-result");
const status = page => page.locator(".ws-search-status");
const location = page => new URL(page.url()).searchParams;
const rowIds = page => rows(page).evaluateAll(items => items.map(item =>
  new URL(item.querySelector(".ws-search-record").href).searchParams.get("record")));

async function open(page, origin, params) {
  await page.goto(new URL("?" + new URLSearchParams(params), origin).href);
}

async function expectCount(page, count) {
  await status(page).filter({ hasText: new RegExp("^" + count.toLocaleString("en") + " results?$") }).waitFor();
}

async function chooseDating(page, label) {
  const dating = page.locator(".ws-search-date-field details");
  await dating.locator("summary").press("Enter");
  await dating.getByRole("button", { name: new RegExp("^" + label + "(?: \\(.*\\))?$") }).press("Enter");
}

async function workspaceManifest(page) {
  return page.evaluate(async () => {
    const response = await fetch("./data/workspace.json");
    if (!response.ok) throw new Error("Workspace catalogue unavailable");
    return response.json();
  });
}

async function checkNavigation(page) {
  const expected = ["Collections", "Explore", "Map", "Space-time cube", "Institutions"];
  const links = page.getByRole("navigation", { name: "Views" }).getByRole("link");
  assert.deepEqual(await links.allTextContents(), expected);
}

async function checkOpenAndSave(page, expectedId) {
  const row = rows(page).first();
  const hit = row.locator(".ws-search-record");
  const save = row.locator(".ws-search-save");
  const detail = row.locator(".ws-search-detail");
  const input = queryInput(page);
  const oldInput = await input.elementHandle();
  const ids = await rowIds(page);
  const existingURL = location(page);
  assert.equal(ids[0], expectedId);
  assert.match(await save.getAttribute("aria-label"), /^Save/);
  await hit.press("Enter");
  await detail.locator(".ws-object-card").waitFor();
  await page.waitForURL(url => url.searchParams.get("record") === expectedId);
  assert.equal(await hit.getAttribute("aria-expanded"), "true");
  assert.equal(await oldInput.evaluate(el => el.isConnected), true, "Opening a hit retains the search surface");
  assert.deepEqual(await rowIds(page), ids);
  for (const key of ["view", "q", "searchCollection", "searchType"]) {
    assert.equal(location(page).get(key), existingURL.get(key));
  }
  await save.click();
  assert.match(await save.getAttribute("aria-label"), /^Remove/);
  assert.equal(await detail.isVisible(), true);
  await page.reload();
  await detail.locator(".ws-object-card").waitFor();
  assert.match(await save.getAttribute("aria-label"), /^Remove/);
  await hit.press("Escape");
  await detail.waitFor({ state: "hidden" });
  assert.equal(await hit.getAttribute("aria-expanded"), "false");
  assert.equal(await hit.evaluate(el => el === document.activeElement), true);
  await save.click();
  assert.match(await save.getAttribute("aria-label"), /^Save/);
}

async function checkBackAfterPagination(page) {
  const date = page.locator(".ws-search-date-field summary");
  await chooseDating(page, "Dated");
  await expectCount(page, 42);
  await page.getByRole("button", { name: "Show more results" }).press("Enter");
  const hit = rows(page).nth(30).locator(".ws-search-record");
  await hit.waitFor();
  const searchURL = page.url();
  const position = () => hit.evaluate(el => ({
    focused: el === document.activeElement,
    count: document.querySelectorAll(".ws-search-result").length,
    top: el.getBoundingClientRect().top,
  }));
  const before = await position();
  assert.equal(before.focused, true);
  await hit.press("Enter");
  await rows(page).nth(30).locator(".ws-search-detail .ws-object-card").waitFor();
  await page.goBack();
  await page.waitForURL(searchURL);
  await hit.waitFor();
  await page.waitForFunction(() => document.activeElement === document.querySelectorAll(".ws-search-record")[30]);
  const restored = await position();
  assert.equal(await date.innerText(), "Dated");
  assert.equal(restored.count, before.count);
  assert.ok(Math.abs(restored.top - before.top) <= 1, JSON.stringify({ before, restored }));
  await page.reload();
  await hit.waitFor();
}

async function checkBasketReturn(page, origin) {
  const recordId = "127023c9-4579-4255-85e8-5b27357eebce";
  await open(page, origin, { view: "collections" });
  await page.locator('[data-key="selection-albertina"]').check();
  await page.locator('[data-key="collection-open-full"]').click();
  await page.getByRole("link", { name: "Search all collections", exact: true }).click();
  await queryInput(page).fill(query);
  await queryInput(page).press("Enter");
  await expectCount(page, 51);
  const sort = page.locator(".ws-search-group .ws-column-title").first();
  await sort.locator("summary").press("Enter");
  await sort.getByRole("button", { name: "Title A–Z", exact: true }).press("Enter");
  const firstBatch = await rowIds(page);
  assert.equal(firstBatch.length, 30);
  assert.ok(!firstBatch.includes(recordId));
  await page.getByRole("button", { name: "Show more results" }).press("Enter");
  const expected = await rowIds(page);
  assert.equal(new Set(expected).size, 51);
  const mak = page.locator('.ws-search-group[data-collection^="mak-"]');
  const dating = mak.locator(".ws-column-date");
  await dating.locator("summary").press("Enter");
  await dating.getByRole("button", { name: "Oldest first", exact: true }).press("Enter");
  assert.equal(await rows(page).count(), 51);
  assert.equal(location(page).get("searchSort"), "oldest");
  assert.equal(await dating.locator("summary").evaluate(node => node === document.activeElement), true);
  assert.equal(await page.locator('.ws-column-date summary[data-sort-active="oldest"]').count(),
    await page.locator(".ws-search-group").count());
  const titleSort = mak.locator(".ws-column-title");
  await titleSort.locator("summary").press("Enter");
  await titleSort.getByRole("button", { name: "Title A–Z", exact: true }).press("Enter");
  assert.deepEqual(await rowIds(page), expected);
  const result = page.locator(`.ws-search-result[data-record-id="${recordId}"]`);
  const trigger = result.locator(".ws-search-record");
  await trigger.press("Enter");
  const card = result.locator(".ws-search-detail");
  await card.getByText("Image could not be loaded.", { exact: true }).waitFor();
  await card.getByRole("link", { name: /Image rights.*Public Domain Mark/ }).waitFor();
  const bookmark = result.locator(".ws-search-save");
  await bookmark.press("Enter");
  assert.equal(await bookmark.getAttribute("aria-pressed"), "true");
  const position = () => page.locator("#workspace-main").evaluate(main => main.scrollTop);
  const before = await position();
  assert.ok(before > 0);
  const exploreUrl = page.url();

  await page.locator("#workspace-basket").click();
  const saved = page.locator(`tr[data-record-id="${recordId}"]`);
  await saved.waitFor();
  assert.equal(await page.locator(".ws-explorer tr[data-record-id]").count(), 1);
  await page.screenshot({ path: path.join(output, "m3-basket.png") });
  await page.goBack();
  await page.waitForURL(exploreUrl);
  await card.getByText("Image could not be loaded.", { exact: true }).waitFor();
  assert.deepEqual(await rowIds(page), expected);
  assert.equal(location(page).get("searchSort"), "title");
  assert.ok(Math.abs(await position() - before) <= 1);
  assert.equal(await bookmark.evaluate(node => node === document.activeElement), true);
  await page.screenshot({ path: path.join(output, "m3-return.png") });
  await bookmark.press("Escape");
  await card.waitFor({ state: "hidden" });
  assert.equal(await trigger.evaluate(node => node === document.activeElement), true);
  await bookmark.press("Enter");
  assert.equal(await bookmark.getAttribute("aria-pressed"), "false");
}

async function checkLegacyLinks(page, origin, expectedId, full) {
  const filters = full ? { searchCollection: "albertina", searchType: "print" } : {};
  for (const legacy of [{ view: "search" }, { view: "explorer", scope: "search" }]) {
    await open(page, origin, { ...legacy, ...filters, q: query, record: expectedId });
    await page.waitForURL(url => url.searchParams.get("view") === "explore");
    await rows(page).first().locator(".ws-search-detail .ws-object-card").waitFor();
    assert.equal(await queryInput(page).inputValue(), query);
    assert.equal(location(page).get("scope"), "search");
    assert.equal(location(page).get("record"), expectedId);
    if (full) assert.deepEqual(await rowIds(page), albertinaPrints);
  }
  const work = JSON.stringify({ collections: { [workingCollection]: null } });
  await open(page, origin, { view: "explorer", work });
  await rows(page).first().waitFor();
  assert.equal(location(page).get("view"), "explore");
  assert.equal(location(page).get("scope"), "collections");
  assert.deepEqual(JSON.parse(location(page).get("work")).collections, { [workingCollection]: null });
  await open(page, origin, { view: "explorer", mode: "basket", work });
  await page.locator(".ws-basket-empty").waitFor();
  assert.equal(location(page).get("view"), "explore");
  assert.equal(location(page).get("mode"), "basket");
}

async function checkSelectedCollections(page, origin) {
  const work = JSON.stringify({ collections: { albertina: null } });
  await open(page, origin, { view: "explorer", work });
  await expectCount(page, 137747);
  const workingLink = rows(page).first().locator(".ws-search-record");
  const workingUrl = new URL(await workingLink.getAttribute("href"), origin);
  assert.equal(workingUrl.searchParams.get("scope"), "collections");
  await page.goto(workingUrl.href);
  await rows(page).first().locator(".ws-object-card").waitFor();
  const input = queryInput(page);
  await input.fill(query);
  await input.press("Enter");
  await expectCount(page, 20);
  assert.equal(location(page).get("scope"), "work-search");
  await page.getByRole("link", { name: "Search all collections", exact: true }).click();
  await expectCount(page, 51);
  assert.equal(location(page).get("scope"), "search");
  await page.getByRole("link", { name: "Search selected collections", exact: true }).click();
  await expectCount(page, 20);
  await page.getByRole("button", { name: "Reset search" }).press("Enter");
  await expectCount(page, 137747);
  assert.equal(location(page).get("scope"), "collections");
  assert.deepEqual(JSON.parse(location(page).get("work")).collections, { albertina: null });
  assert.equal(await input.inputValue(), "");
  assert.equal(await rows(page).count(), 30);
  await page.locator("select[name=type]").selectOption("print");
  await page.waitForFunction(() => {
    const text = document.querySelector(".ws-search-status")?.textContent;
    return text?.endsWith(" results") && text !== "137,747 results";
  });
  const count = (await status(page).textContent()).split(" ")[0];
  await page.getByRole("navigation", { name: "Views" }).getByRole("link", { name: "Map", exact: true }).click();
  await page.locator(".wg-coverage").filter({ hasText: "of " + count + " objects" }).waitFor();
  assert.equal(location(page).get("scope"), "work-search");
  await page.reload();
  await page.locator(".wg-coverage").filter({ hasText: "of " + count + " objects" }).waitFor();
}

async function checkItineraryNavigation(page, origin) {
  await open(page, origin, { view: "map", case: "charlemagne", work: JSON.stringify({ collections: { albertina: null } }) });
  await page.locator(".wg-summary").getByText("Charlemagne’s journey to Rome", { exact: true }).waitFor();
  await page.locator(".wg-stage .wg-scene canvas").waitFor();
  assert.equal(location(page).get("view"), "map");
  assert.equal(location(page).get("case"), "charlemagne");
  assert.deepEqual(JSON.parse(location(page).get("work")).collections, { albertina: null });
  const station = page.getByRole("heading", { name: "Stay in Ravenna", exact: true });
  await page.getByRole("combobox", { name: "Station" }).selectOption("ravenna");
  await station.waitFor();
  assert.equal(location(page).get("station"), "ravenna");
  await page.getByRole("link", { name: "Space-time cube", exact: true }).click();
  await station.waitFor();
  assert.equal(location(page).get("view"), "cube");
  assert.equal(location(page).get("station"), "ravenna");
  await page.reload();
  await station.waitFor();
  await page.getByRole("link", { name: "Exit itinerary", exact: true }).click();
  assert.equal(location(page).get("view"), "cube");
  assert.equal(location(page).has("case"), false);
  assert.deepEqual(JSON.parse(location(page).get("work")).collections, { albertina: null });
  await page.goBack();
  await station.waitFor();
  assert.equal(location(page).get("case"), "charlemagne");
  await page.goBack();
  await station.waitFor();
  assert.equal(location(page).get("view"), "map");
  await page.goBack();
  await page.getByRole("heading", { name: "Imperial coronation", exact: true }).waitFor();
  assert.equal(location(page).has("station"), false);
}

async function checkGlobalReset(page, origin) {
  await open(page, origin, { view: "explore", scope: "search", q: query, searchCollection: "albertina",
    searchType: "drawing", searchDate: "dated", searchSort: "title", record: "e4b80b24-69dd-4052-ae77-78c58f03bb37" });
  await page.locator(".ws-object-card").waitFor();
  await page.getByRole("button", { name: "Reset search" }).press("Enter");
  await page.waitForURL(url => !url.searchParams.has("q"));
  assert.deepEqual([...location(page)], [["view", "explore"], ["scope", "search"]]);
  assert.equal(await queryInput(page).inputValue(), "");
  assert.equal(await queryInput(page).evaluate(input => input === document.activeElement), true);
  assert.equal(await rows(page).count(), 0);
  assert.equal(await page.locator(".ws-search-refine").isVisible(), false);
  assert.equal(await page.locator(".ws-search-label").innerText(), "All collections");
  await page.reload();
  await queryInput(page).waitFor();
  assert.equal(await rows(page).count(), 0);
  assert.equal(await page.getByRole("button", { name: "Reset search" }).count(), 0);
}

async function checkHighlightsAndMode(page, origin) {
  await open(page, origin, { view: "explore", scope: "search", q: "Ok" });
  await expectCount(page, 35);
  await page.locator(".ws-search-mode").getByText("Full text", { exact: true }).waitFor();
  const firstHit = rows(page).first().locator(".ws-search-excerpt mark").first();
  assert.equal(await firstHit.innerText(), "ÖK");
  assert.notEqual(await firstHit.evaluate(node => getComputedStyle(node).backgroundColor), "rgba(0, 0, 0, 0)");
  await open(page, origin, { view: "explore", scope: "search", q: query });
  await expectCount(page, 51);
  await page.locator(".ws-search-mode").getByText("Name variants", { exact: true }).waitFor();
  const input = queryInput(page);
  await input.focus();
  await input.press("ArrowDown");
  await input.press("Enter");
  await page.waitForURL(url => url.searchParams.get("searchMode") === "text");
  await page.locator(".ws-search-mode").getByText("Full text", { exact: true }).waitFor();
  await page.reload();
  await page.locator(".ws-search-mode").getByText("Full text", { exact: true }).waitFor();
}

/** Map and Cube open with a named example, which gives way to every selection and never becomes one itself. */
/** On a phone the filters wait behind one button, which says how many are set, and the first result is in sight. */
async function checkPhoneFilters(page) {
  const filters = page.getByRole("button", { name: /^Filters/ });
  const type = page.locator('.ws-search-refine select[name="type"]');
  await page.locator("#workspace-main").evaluate(main => { main.scrollTop = 0; });
  assert.equal(await type.isVisible(), false);
  const top = await page.locator(".ws-search-result").first().evaluate(row => row.getBoundingClientRect().top);
  assert.ok(top < 500, "the first result starts at " + top);
  assert.match(await filters.innerText(), /^Filters( \(\d\))?$/);
  const before = Number((await filters.innerText()).match(/\d/)?.[0] ?? 0);
  await filters.click();
  assert.equal(await page.getByText("Values added by a rule or a language model (LLM)").isVisible(), true);
  const chosen = await type.inputValue();
  const other = await type.locator("option").evaluateAll((options, value) => options.map(option => option.value).find(option => option && option !== value), chosen);
  await type.selectOption(other);
  await page.getByRole("button", { name: `Filters, ${chosen ? before : before + 1} set` }).waitFor();
  await type.selectOption(chosen);
  await page.getByRole("button", { name: before ? `Filters, ${before} set` : "Filters", exact: true }).waitFor();
  await filters.click();
  assert.equal(await type.isVisible(), false);
}

async function checkExample(page, origin) {
  const scope = page.locator(".wg-scope strong");
  const views = page.getByRole("navigation", { name: "Views" });
  for (const view of ["map", "cube"]) {
    await open(page, origin, { view });
    await scope.getByText("Example: Volkskundemuseum Wien", { exact: true }).waitFor();
    assert.equal(location(page).has("work"), false);
    await page.getByRole("checkbox", { name: "Place mentioned, reason not given" }).waitFor();
    await page.getByRole("button", { name: "Explain the marks" }).focus();
    await page.getByRole("tooltip").filter({ hasText: "No person has confirmed it." }).waitFor();
    // An arrow names places and leads to exactly these places.
    const arrow = page.locator(".wg-offscreen button").first();
    const places = Number((await arrow.innerText()).match(/ (\d+) more places?$/)[1]);
    await arrow.click();
    await page.locator(".wg-list-scope").getByText(/^Outside the picture, /).waitFor();
    const named = await page.locator(".wg-rows > li > button").allInnerTexts();
    assert.equal(new Set(named.map(name => name.replace(/( \([^()]*\))?, [\d,]+ objects?$/, ""))).size, places);
  }
  assert.equal(await page.getByRole("button", { name: "Turn left" }).isVisible(), false);
  await page.locator(".wg-orbit-tools summary").press("Enter");
  await page.getByRole("button", { name: "Turn left" }).click();
  assert.equal(await page.locator("#wg-floor").inputValue(), "places");
  await views.getByRole("link", { name: "Explore", exact: true }).click();
  await page.locator(".ws-search-label").getByText("All collections", { exact: true }).waitFor();
  await page.goBack();
  await page.getByRole("button", { name: "Choose collections" }).click();
  const find = page.getByRole("searchbox", { name: "Find a collection" });
  await find.fill("GRAZ");
  assert.deepEqual(await page.locator(".collection-row:visible h2").allInnerTexts(), ["Franziskanerkloster Graz", "Graz Museum"]);
  await find.fill("no such name");
  await page.getByText("No collection is called “no such name”.", { exact: true }).waitFor();
  await find.fill("");
  // The effect of a tick far down the list shows without scrolling.
  await page.locator(".collection-row input[data-key^=selection]").last().check();
  assert.equal(await page.locator('[data-key="collection-open-cube"]').evaluate(button => {
    const { top, bottom } = button.getBoundingClientRect();
    return top > 0 && bottom < innerHeight;
  }), true);
  await page.locator(".collection-row input[data-key^=selection]").last().uncheck();
  await page.locator('[data-key="selection-graz-museum"]').check();
  assert.equal(await page.locator(".collection-page input:checked[data-key^=selection]").count(), 1);
  await page.locator('[data-key="collection-open-cube"]').click();
  await scope.getByText("Graz Museum", { exact: true }).waitFor();
  await views.getByRole("link", { name: "Map", exact: true }).click();
  await page.waitForURL(url => url.searchParams.get("view") === "map");
  await scope.getByText("Graz Museum", { exact: true }).waitFor();
  assert.equal(await page.getByRole("button", { name: "Choose collections" }).count(), 0);
  await open(page, origin, { view: "map" });
  await page.locator(".wg-legend summary").first().click();
  await page.getByRole("button", { name: "Unplotted objects" }).click();
  await page.locator(".ws-explorer tr[data-record-id]").first().waitFor();
}

/** A record of the Keltenmuseum supplies its year twice and its creator with and without years. */
async function checkRepeatedValues(page, origin) {
  await open(page, origin, { view: "explore", scope: "search", q: "Großscheiblhuberhaus",
    record: "ac642c75-6798-45e0-99cd-7f06daece183" });
  const card = page.locator(".ws-object-card");
  await card.waitFor();
  const lines = (await card.innerText()).split("\n").map(line => line.trim());
  assert.equal(lines.filter(line => line === "1894").length, 1, lines.join(" | "));
  assert.ok(lines.includes("Also recorded as Period"));
  assert.ok(lines.includes("Saline Hallein (k.k. Verwaltung): 1816 - 1918"));
  assert.ok(lines.includes("This tool has no type for “Historisches Artefakt”."));
  assert.deepEqual(await card.locator(".ws-object-links a").allInnerTexts(),
    ["Kulturpool record", "Original record (sammlung-online.keltenmuseum.at)", "Data file (JSON)"]);
  assert.equal(await page.locator(".ws-column-type").count(), 0);
}

async function checkSearch(page, origin, release, setFailure) {
  const full = release === "S3";
  const expectedCount = full ? 51 : 1;
  await open(page, origin, { view: "collections" });
  await page.getByRole("link", { name: "Explore", exact: true }).click();
  const input = queryInput(page);
  await input.waitFor();
  await checkNavigation(page);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(output, release + "-entry.png") });
  const start = performance.now();
  await input.fill(query);
  await input.press("Enter");
  await expectCount(page, expectedCount);
  console.log(release + " keyword search: " + expectedCount + " records in " + Math.round(performance.now() - start) + " ms");
  assert.equal(location(page).get("view"), "explore");
  assert.equal(location(page).get("q"), query);
  assert.equal(await page.locator(".ws-search-actions").getByRole("link", { name: "Explorer", exact: true }).count(), 0);
  if (full) assert.equal(await page.locator(".ws-search-geography").count(), 0);
  await page.screenshot({ path: path.join(output, release + "-karl.png") });
  if (full) {
    const groups = page.locator(".ws-search-group");
    const mak = page.locator('.ws-search-group[data-collection^="mak-"]');
    const firstGroup = groups.first();
    const columns = await firstGroup.locator(".ws-search-columns").boundingBox();
    assert.ok(columns.y > (await firstGroup.getByRole("heading").boundingBox()).y);
    assert.ok(columns.y < (await rows(page).first().boundingBox()).y);
    assert.ok((await firstGroup.locator("h2").boundingBox()).y < (await rows(page).first().boundingBox()).y);
    assert.equal(await firstGroup.getByRole("img", { name: "Unclassified" }).first().innerText(), "");
    const albertina = rows(page).filter({ has: page.locator('[data-search-key="record-e4b80b24-69dd-4052-ae77-78c58f03bb37"]') });
    await albertina.locator(".ws-search-record").press("Enter");
    const albertinaCard = albertina.locator(".ws-object-card");
    const facts = albertinaCard.locator(".ws-object-summary");
    await facts.getByRole("link", { name: "CC0 1.0", exact: true }).waitFor();
    assert.equal((await facts.innerText()).split("\n").filter(value => value === "1510").length, 1);
    await facts.getByText("Catalogue date", { exact: true }).waitFor();
    await facts.getByText("Read as creation date by a rule of this tool", { exact: true }).waitFor();
    await albertinaCard.getByRole("link", { name: "Image rights: Public Domain Mark" }).waitFor();
    assert.equal(await albertinaCard.locator("details").count(), 0);
    await albertina.locator(".ws-search-record").press("Enter");
    assert.equal(await rows(page).count(), 30);
    assert.equal(await mak.locator(".ws-search-result").count(), 1);
    await page.getByRole("button", { name: "Show more results" }).press("Enter");
    assert.equal(await rows(page).count(), 51);
    assert.equal(await mak.count(), 1);
    assert.equal(await mak.locator(".ws-search-result").count(), 6);
    assert.deepEqual(await groups.locator("h2 .num").evaluateAll(nodes =>
      nodes.map(node => node.firstChild.textContent)), ["20", "9", "6", "6", "5", "4", "1"]);
    assert.equal(new Set(await rowIds(page)).size, 51);
    assert.equal((await rowIds(page))[39], "127023c9-4579-4255-85e8-5b27357eebce");
    const art = rows(page).nth(39);
    await art.locator(".ws-search-record").press("Enter");
    await art.locator(".ws-object-card").waitFor();
    assert.match(await art.locator(".ws-object-card").innerText(), /Andachtsbild, kleines/);
    const summary = art.locator(".ws-object-summary");
    await summary.getByText("Inventory number", { exact: true }).waitFor();
    assert.equal(await summary.getByText("AÖMV/15932", { exact: true }).count(), 1);
    assert.equal(await summary.getByText("Current location", { exact: true }).count(), 0);
    assert.equal(await art.getByRole("link", { name: /^Original record/ }).count(), 1);
    const date = summary.locator(".ws-field-note").filter({ hasText: "Catalogue wording" });
    await date.waitFor();
    assert.match(await date.innerText(), /2\. Hälfte 18\. Jh\./);
    await page.screenshot({ path: path.join(output, "s3-explore-object-desktop.png") });
    await page.setViewportSize({ width: 360, height: 740 });
    await art.scrollIntoViewIfNeeded();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 360);
    assert.equal(await page.locator("#workspace-main").evaluate(main => main.scrollWidth), 360);
    await page.screenshot({ path: path.join(output, "s3-explore-object-mobile.png") });
    await page.setViewportSize({ width: 1280, height: 800 });
    const artTitle = art.locator(".ws-search-record");
    await artTitle.press("Enter");
    assert.equal(await artTitle.getAttribute("aria-expanded"), "false");
    assert.equal(await artTitle.evaluate(node => node === document.activeElement), true);
    await page.setViewportSize({ width: 360, height: 740 });
    await checkPhoneFilters(page);
    await page.setViewportSize({ width: 1280, height: 800 });
  }

  await input.fill("Carolus");
  const suggestion = page.getByRole("option", { name: "Carolus Magnus", exact: true });
  await suggestion.getByText(expectedCount + (full ? " results" : " result"), { exact: true }).waitFor();
  await input.press("ArrowDown");
  assert.ok(await input.getAttribute("aria-activedescendant"));
  await input.press("Escape");
  assert.equal(await input.getAttribute("aria-expanded"), "false");
  await input.press("ArrowDown");
  await suggestion.waitFor();
  await input.press("ArrowDown");
  await input.press("Enter");
  await page.waitForURL(url => url.searchParams.get("q") === "Carolus Magnus");
  await expectCount(page, expectedCount);

  await input.fill(query);
  await input.press("Enter");
  await expectCount(page, expectedCount);
  const expectedId = full ? albertinaPrints[0] : "56bd2025-8153-4b25-89aa-cda22da12362";
  if (full) {
    await checkBackAfterPagination(page);
    await chooseDating(page, "Any date");
    await expectCount(page, 51);
    const collectionFilter = page.locator("select[name=collection]");
    assert.equal(await collectionFilter.locator('option[value="fahrradmuseum-ybbs"]').count(), 0);
    await open(page, origin, { view: "explore", scope: "search", q: query, searchCollection: "fahrradmuseum-ybbs" });
    await page.getByText("No results for “Karl der Große” in Fahrradmuseum Ybbs.", { exact: true }).waitFor();
    assert.equal(await collectionFilter.inputValue(), "fahrradmuseum-ybbs");
    await page.getByRole("button", { name: "Clear filters" }).press("Enter");
    await expectCount(page, 51);
    await page.locator("select[name=collection]").selectOption("albertina");
    await expectCount(page, 20);
    assert.equal(location(page).get("searchCollection"), "albertina");
    await page.locator("select[name=type]").selectOption("print");
    await expectCount(page, 7);
    assert.equal(location(page).get("searchType"), "print");
    assert.deepEqual(await rowIds(page), albertinaPrints);
  }
  await checkOpenAndSave(page, expectedId);
  await checkLegacyLinks(page, origin, expectedId, full);
  if (full) {
    await checkSelectedCollections(page, origin);
    await open(page, origin, { view: "cube", cubeFloor: "correspondence",
      cubeWriter: "dd456ab9-da68-488c-bb7f-fa0336c07d5b", work: JSON.stringify({
        collections: { "wienbibliothek-im-rathaus": null }, placeRole: "depicted" }) });
    await page.locator("#wg-floor").waitFor();
    assert.deepEqual(await page.locator("#wg-floor option").allTextContents(), ["Places", "Object types"]);
    assert.equal(location(page).has("cubeWriter"), false);
    assert.equal(location(page).get("cubeFloor"), "auto");
    await open(page, origin, { view: "home" });
    assert.equal(await page.getByRole("link", { name: /Swoboda/ }).count(), 0);
    await page.getByRole("link", { name: "Klimt", exact: true }).click();
    await page.waitForURL(url => url.searchParams.get("q") === "Klimt");
    await rows(page).first().waitFor();
    await checkExample(page, origin);
    // Keep checking the earlier search example through its deep link.
    await open(page, origin, { view: "cube", scope: "search", q: "Weltausstellung", cubeFloor: "types" });
    await page.locator("#wg-floor").waitFor();
    assert.equal(await page.locator("#wg-floor").inputValue(), "types");
    assert.equal(location(page).get("q"), "Weltausstellung");
    await checkGlobalReset(page, origin);
    await checkHighlightsAndMode(page, origin);
    await checkRepeatedValues(page, origin);
  }
  await open(page, origin, { view: "search", q: "zzqqxxnonexistent" });
  await page.getByText(/No results for/).waitFor();
  assert.equal(await rows(page).count(), 0);
  await chooseDating(page, "Dated");
  await page.getByRole("button", { name: "Clear filters" }).press("Enter");
  assert.equal(location(page).has("searchDate"), false);
  assert.equal(await queryInput(page).inputValue(), "zzqqxxnonexistent");

  setFailure(true);
  await open(page, origin, { view: "search", q: query });
  await page.getByText(/The search index is unavailable/).waitFor();
  setFailure(false);
  await page.getByRole("button", { name: "Retry" }).click();
  await expectCount(page, expectedCount);
  console.log(release + " unified navigation, inline details, basket, legacy links and retry passed.");
}

async function examine(browser, { origin, release, data }) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  let simulateFailure = false;
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (simulateFailure && url.pathname.includes("/search-terms-")) {
      return route.fulfill({ status: 503, body: "" });
    }
    if (!data) return route.continue();
    const isData = url.pathname.startsWith("/data/");
    const root = isData ? data : site;
    const file = path.resolve(root, decodeURIComponent(url.pathname.slice(isData ? 6 : 1)) || "index.html");
    assert.ok(file.startsWith(root + path.sep));
    try {
      await route.fulfill({ path: file });
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
      await route.fulfill({ status: 404, body: "" });
    }
  });
  try {
    await checkSearch(page, origin, release, value => { simulateFailure = value; });
    if (release === "S3") {
      await checkBasketReturn(page, origin);
      const exploreUrl = page.url();
      await page.goto(new URL("?view=about#collection-selection", origin).href);
      const collections = page.locator('[data-view="collections"]');
      await collections.waitFor();
      assert.equal(location(page).get("view"), "collections");
      assert.equal(new URL(page.url()).hash, "#collection-selection");
      assert.equal(await page.getByRole("link", { name: "About", exact: true }).count(), 0);
      await collections.locator("[data-collection]").first().waitFor();
      const displayed = await collections.locator("[data-collection]").evaluateAll(items =>
        items.map(item => item.dataset.collection));
      assert.deepEqual(displayed.sort(), (await workspaceManifest(page)).collections.map(c => c.id).sort());
      await page.setViewportSize({ width: 360, height: 740 });
      await collections.locator('[data-key="selection-albertina"]').check();
      const selection = collections.locator(".collection-selection-heading");
      await selection.getByRole("button", { name: "Open in Explore" }).waitFor();
      assert.equal(await selection.evaluate(row => row.scrollWidth <= row.clientWidth), true);
      await selection.getByRole("button", { name: "Clear selection" }).press("Enter");
      await selection.waitFor({ state: "detached" });
      await page.locator("#workspace-home").click();
      await page.locator(".ws-home-footer").waitFor();
      assert.equal(await page.locator(".ws-home-examples a").count(), 3);
      assert.equal(await page.locator("#workspace-main").evaluate(main => main.scrollWidth), 360);
      await page.screenshot({ path: path.join(output, "s3-home-mobile.png") });
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.screenshot({ path: path.join(output, "s3-home-desktop.png") });
      const works = page.getByRole("combobox", { name: "Select a work" });
      await works.waitFor();
      const choices = await works.locator("option").evaluateAll(options => options.map(option => option.value));
      assert.ok(choices.length > 1);
      const another = choices.find(id => id && id !== choices[0]);
      await works.selectOption(another);
      const selectedTitle = await works.locator("option:checked").textContent();
      assert.deepEqual(await page.locator(".karl-detail").evaluate(panel =>
        [...panel.childNodes].filter(node => node.nodeType === Node.TEXT_NODE).map(node => node.textContent)), []);
      const openRecord = page.locator(".karl-cube figcaption").getByRole("link", { name: selectedTitle, exact: true });
      const recordUrl = new URL(await openRecord.getAttribute("href"), origin);
      assert.equal(recordUrl.searchParams.get("record"), another);
      assert.equal(recordUrl.searchParams.get("q"), query);
      await page.goBack();
      await collections.waitFor();
      await page.goBack();
      await page.waitForURL(exploreUrl);
      await expectCount(page, 51);
      await page.getByRole("link", { name: "Collections", exact: true }).click();
      await collections.waitFor();
      assert.equal(location(page).get("view"), "collections");
      await page.goBack();
      await page.waitForURL(exploreUrl);
      await expectCount(page, 51);
      await checkItineraryNavigation(page, origin);
      const work = JSON.stringify({ collections: { albertina: null } });
      await open(page, origin, { view: "explore", scope: "work-search", work, q: query });
      await expectCount(page, 20);
      const input = queryInput(page);
      await input.fill("Gra");
      const choicesList = page.locator("#ws-search-suggestions");
      await input.press("ArrowDown");
      await input.press("ArrowDown");
      await input.press("Enter");
      await page.waitForURL(url => url.searchParams.get("q") === "Gra" && url.searchParams.get("searchMode") === "text");
      await input.fill("Gra");
      await choicesList.getByRole("option", { name: "graf", exact: true })
        .getByText("346 results", { exact: true }).waitFor();
      assert.deepEqual(await choicesList.getByRole("option").evaluateAll(items =>
        items.map(item => item.getAttribute("aria-label"))), ["Search for “Gra”", "Graben", "graf"]);
      await input.press("ArrowDown");
      await input.press("ArrowDown");
      await input.press("Enter");
      await expectCount(page, 212);
    }
    if (data && JSON.parse(await fs.readFile(path.join(data, "workspace.json"), "utf8")).search.prefixes) {
      const work = JSON.stringify({ collections: { [workingCollection]: null } });
      await open(page, origin, { view: "explore", scope: "work-search", work, q: "baedek* konstantinop*" });
      await expectCount(page, 1);
      assert.deepEqual(await rowIds(page), ["2d72ff32-ffd9-4c35-9ff7-1959bfac591c"]);
    }
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}

(async () => {
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    const [arg, s3Data] = process.argv.slice(2);
    if (arg?.startsWith("http")) {
      await examine(browser, { origin: new URL(arg).origin, release: "S3" });
    } else {
      const origin = "http://search.test";
      await examine(browser, { origin, release: "S2", data: path.resolve(arg ?? "site/data") });
      await examine(browser, { origin, release: "S3", data: path.resolve(s3Data ?? "data/site/full-open/data") });
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
