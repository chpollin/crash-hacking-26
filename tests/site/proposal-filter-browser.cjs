// Usage: node tests/site/proposal-filter-browser.cjs http://127.0.0.1:8849/
// These counts describe the full open-data release 22fa4ac4305126b9c6c6ec56.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const origin = process.argv[2] || "http://127.0.0.1:8849/";
const collections = {
  albertina: ["photo"],
  "graz-museum": ["photo"],
  "juedisches-museum-der-stadt-wien-gmbh": ["photo"],
  "mak-museum-fuer-angewandte-kunst-wien": ["photo"],
  "museum-der-moderne-salzburg": ["photo"],
  "universitaet-wien": null,
};
const record = "fce94f17-f7c8-4fcf-af0a-bef7bc6458e5";

async function open(page, params) {
  const url = new URL(origin);
  url.search = new URLSearchParams({ view: "explore", ...params });
  await page.goto(url.href, { waitUntil: "domcontentloaded" });
}

async function status(page, text) {
  await page.getByText(text, { exact: true }).and(page.locator(".ws-search-status")).waitFor();
}

async function checkPresentationLinks(page) {
  await open(page, { view: "home" });
  const cube = page.getByRole("link", { name: "Open the space-time cube", exact: true });
  await cube.waitFor();
  const homeLink = new URL(await cube.getAttribute("href"), origin);
  await page.goto(homeLink.href);
  // The counts depend on the coordinates of the served build, so they are read from its catalogue.
  const catalogue = await (await page.request.get(new URL("data/workspace.json", origin).href)).json();
  const { cube: drawn } = catalogue.collections.find(({ id }) => id === "wienbibliothek-im-rathaus");
  assert.ok(drawn > 80_000, `${drawn} objects in the cube`);
  await page.locator(".wg-coverage").filter({ hasText: `${drawn.toLocaleString("en")} of 166,012` }).waitFor();

  const { vienna1848Href } = await import("../../site/workspace/presentation-examples.js");
  await page.goto(new URL(vienna1848Href, origin).href);
  const start = page.locator(".wg-coverage").filter({ hasText: /^[\d,]+ of 166,012/ });
  await start.waitFor();
  const vienna = await start.innerText();
  assert.ok(Number(vienna.split(" ")[0].replaceAll(",", "")) > 2_000, vienna);
  const coverage = page.locator(".wg-coverage").filter({ hasText: vienna });
  const navigation = page.getByRole("navigation", { name: "Views" });
  await navigation.getByRole("link", { name: "Map", exact: true }).click();
  await coverage.waitFor();
  await page.reload();
  await coverage.waitFor();
  await navigation.getByRole("link", { name: "Explore", exact: true }).click();
  await page.locator(".ws-search-status").filter({ hasText: "166,012 results" }).waitFor();
  const filters = new URL(page.url()).searchParams;
  assert.equal(filters.get("cubeFrom"), "1840");
  assert.equal(filters.get("cubeTo"), "1855");
  assert.deepEqual(filters.getAll("geoRole"), ["publication"]);
  await page.goBack();
  await coverage.waitFor();
  await page.goBack();
  await coverage.waitFor();
}

async function openControls(page) {
  const details = page.locator(".ws-search-proposals");
  if (!(await details.evaluate(element => element.open))) {
    await details.locator("summary").press("Enter");
  }
}

async function inspectFirst(page) {
  await page.locator(".ws-search-record").first().press("Enter");
  const detail = page.locator(".ws-search-detail .ws-object-card");
  await detail.waitFor();
  return detail;
}

async function examine(page) {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const field = page.getByRole("combobox", { name: /^Proposal field\b/ });
  const method = page.getByRole("combobox", { name: /^Proposal method\b/ });
  await open(page, {
    work: JSON.stringify({ collections, connection: null, scope: "full", keys: null,
      includeProposed: false, placeRole: "depicted" }),
    unknownPlaceProposals: "1", geoProposals: "1", cubeFloor: "auto", scope: "collections", record,
  });
  await status(page, "21,296 results");
  await page.locator(`[data-record-id="${record}"] .ws-object-card`).waitFor();
  await openControls(page);
  assert.ok(await method.isDisabled());
  await field.selectOption("place");
  const filtered = page.locator(".ws-search-status").filter({ hasNotText: "21,296" }).filter({ hasText: /^[\d,]+ results$/ });
  await filtered.waitFor();
  const proposed = await filtered.innerText();
  console.log(`${proposed} with a proposed place`);
  await method.selectOption("rule");
  await status(page, proposed);
  const detail = await inspectFirst(page);
  assert.ok(await detail.locator("mark.ws-proposal-match").count() > 0);
  assert.match(await detail.innerText(), /proposed identity|rule proposal|rule-based/i);
  const saved = new URL(page.url()).searchParams;
  assert.equal(saved.get("proposalMethod"), "rule");
  assert.equal(saved.get("proposalField"), "place");
  assert.deepEqual(JSON.parse(saved.get("work")).collections, collections);
  await page.reload({ waitUntil: "domcontentloaded" });
  await status(page, proposed);
  await page.locator(".ws-search-detail .ws-object-card").waitFor();
  await openControls(page);
  assert.equal(await method.inputValue(), "rule");
  await method.selectOption("llm");
  await status(page, "No objects match these proposal filters.");
  await method.selectOption("both");
  await status(page, "No objects match these proposal filters.");
  await field.selectOption("date");
  await method.selectOption("");
  await status(page, "No objects match these proposal filters.");
  await page.getByRole("button", { name: "Clear filters" }).press("Enter");
  await status(page, "21,296 results");
  assert.equal(new URL(page.url()).searchParams.has("proposalField"), false);
  assert.equal(await method.isDisabled(), true);
  await open(page, { scope: "search", searchCollection: "albertina", q: "Marcellus-Theater",
    searchMode: "text", proposalField: "place", proposalMethod: "both" });
  await status(page, "1 result");
  const rome = await inspectFirst(page);
  assert.equal(await rome.locator("mark.ws-proposal-match").innerText(), "Rom");
  assert.match(await rome.innerText(), /LLM proposal/i);
  assert.match(await rome.innerText(), /GND name match/i);
  await page.setViewportSize({ width: 360, height: 740 });
  await openControls(page);
  assert.equal(await page.locator("#workspace-main").evaluate(main => main.scrollWidth <= main.clientWidth), true);
  await open(page, { scope: "search", proposalField: "any", proposalMethod: "both" });
  await status(page, "1 result");
  assert.equal(await page.locator("#ws-search-query").inputValue(), "");
  assert.equal(await page.locator(".ws-search-result").first().getAttribute("data-record-id"),
    "4231bb7f-6bcc-4e66-8985-bb038b396067");
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    page.setDefaultTimeout(60000);
    try {
      await checkPresentationLinks(page);
      await examine(page);
    } catch (error) {
      console.error(page.url(), await page.locator(".ws-search-status").allTextContents());
      throw error;
    }
    console.log("Proposal filters passed for selected collections, full-text results and shared links.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
