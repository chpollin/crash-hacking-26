// Desktop acceptance against the generated sample site, with an independent bin recount.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
const screenshots = path.resolve(site, "../data/site/qa");
const origin = "http://coverage.test";
const overview = origin + "/?ansicht=explore";

async function localAsset(route) {
  const url = new URL(route.request().url());
  if (url.origin !== origin) return route.abort();
  const relative = url.pathname === "/" ? "/index.html" : decodeURIComponent(url.pathname);
  const file = path.resolve(site, "." + relative);
  if (!file.startsWith(site + path.sep)) return route.abort();
  try {
    await route.fulfill({ path: file });
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    await route.fulfill({ status: 404, body: "Missing site asset" });
  }
}

function expectedCoverage({ bins, meta }) {
  const placedAndDated = new Map();
  for (const bin of bins) {
    for (const [provider, count] of Object.entries(bin.prov)) {
      placedAndDated.set(provider, (placedAndDated.get(provider) ?? 0) + count);
    }
  }
  const number = new Intl.NumberFormat("en");
  const hasFullOpen = Object.values(meta.providers).some(provider => Number.isSafeInteger(provider.fullOpenRecords));
  const totals = [0, 0, 0];
  const rows = new Map();
  for (const [key, provider] of Object.entries(meta.providers)) {
    const both = placedAndDated.get(key) ?? 0;
    const { n = 0, years = {}, placeOnly = 0 } = meta.unplacedBy[key] ?? {};
    const dateOnly = Object.values(years).reduce((sum, count) => sum + count, 0);
    const counts = [both + n, both + dateOnly, both + placeOnly];
    counts.forEach((value, index) => { totals[index] += value; });
    const cells = counts.map(value => number.format(value));
    if (hasFullOpen) cells.push(Number.isSafeInteger(provider.fullOpenRecords) ? number.format(provider.fullOpenRecords) : "Unavailable");
    rows.set(provider.name, cells);
  }
  const { composition } = meta;
  assert.deepEqual(totals, [
    meta.records, composition.placeDate + composition.dateOnly, composition.placeDate + composition.placeOnly,
  ]);
  return { rows, hasFullOpen, totals };
}

async function checkCoverage(page, expected) {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", localAsset);
  const dialog = page.getByRole("dialog", { name: "Collection coverage" });
  const open = page.getByRole("button", { name: "Collection coverage", exact: true });

  await page.goto(overview);
  await open.press("Enter");
  await dialog.waitFor();
  const columns = ["Collection", expected.hasFullOpen ? "Sample records" : "Records", "Dated", "Placed"];
  if (expected.hasFullOpen) columns.push("Full OPEN records");
  assert.deepEqual(await dialog.getByRole("columnheader").allTextContents(), columns);
  const readRows = () => dialog.locator("tbody tr").evaluateAll(rows => Object.fromEntries(rows.map(row => {
    const [label, ...cells] = Array.from(row.cells, cell => cell.textContent.trim());
    return [label, cells];
  })));
  assert.equal(await dialog.getByRole("rowheader").count(), expected.rows.size);
  assert.deepEqual(await readRows(), Object.fromEntries(expected.rows));
  const dimensions = await dialog.evaluate(element => {
    const box = element.getBoundingClientRect();
    return { top: box.top, left: box.left, right: box.right, bottom: box.bottom, width: innerWidth, height: innerHeight };
  });
  assert.ok(dimensions.left >= 0 && dimensions.right <= dimensions.width);
  assert.ok(dimensions.top >= 0 && dimensions.bottom <= dimensions.height);
  await page.screenshot({ path: path.join(screenshots, "coverage-1280.png") });
  const close = dialog.getByRole("button", { name: "Close", exact: true });
  assert.ok(await close.evaluate(element => document.activeElement === element));
  await page.keyboard.press("Tab");
  const scroll = dialog.locator(".coverage-scroll");
  assert.ok(await scroll.evaluate(element => document.activeElement === element));
  await page.keyboard.press("End");
  await page.waitForFunction(() => document.querySelector(".coverage-scroll").scrollTop > 0);
  assert.equal(await close.isVisible(), true);
  await page.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  assert.ok(await open.evaluate(element => document.activeElement === element));

  await page.goto(overview + "&provider=albertina&from=1900&to=1909");
  await open.click();
  await dialog.waitFor();
  assert.deepEqual(await readRows(), Object.fromEntries(expected.rows));
  await close.click();
  await dialog.waitFor({ state: "hidden" });
  assert.ok(await open.evaluate(element => document.activeElement === element));
  assert.deepEqual(errors, []);
}

(async () => {
  await fs.mkdir(screenshots, { recursive: true });
  const expected = expectedCoverage(JSON.parse(await fs.readFile(path.join(site, "data/bins.json"), "utf8")));
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await checkCoverage(page, expected);
    console.log(JSON.stringify({ collections: expected.rows.size, sampleRecords: expected.totals[0],
      dated: expected.totals[1], placed: expected.totals[2], fullOpenColumn: expected.hasFullOpen }));
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
