// Usage: node tests/site/full-open-browser.cjs <site-root> [sample|full] [harvest-manifest]
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const root = path.resolve(process.argv[2] ?? "data/site/full-open");
const full = process.argv[3] !== "sample";
const output = path.resolve(__dirname, "../../data/site/qa", full ? "full-open-desktop" : "sample-desktop-baseline");
const viewport = { width: 1280, height: 800 };
const base = "http://full-open.test";

async function localAsset(route, resources) {
  const url = new URL(route.request().url());
  if (url.origin !== base) return route.abort();
  const pathname = url.pathname === "/" ? "/index.html" : decodeURIComponent(url.pathname);
  const file = path.resolve(root, "." + pathname);
  try {
    if (!file.startsWith(root + path.sep)) throw Error("Outside site");
    const stat = await fs.stat(file);
    resources.push([url.pathname, stat.size]);
    await route.fulfill({ path: file, headers: { "cache-control": "no-store" } });
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    await route.fulfill({ status: 404, body: "Missing site asset" });
  }
}

async function time(action, locator) {
  const start = performance.now();
  await action();
  await locator.waitFor();
  return Math.round(performance.now() - start);
}

(async () => {
  const { meta } = JSON.parse(await fs.readFile(path.join(root, "data/bins.json"), "utf8"));
  const catalogue = await fs.readFile(path.join(root, "data/workspace.json"), "utf8")
    .then(JSON.parse).catch(error => {
      if (error.code !== "ENOENT") throw error;
      return null;
    });
  const source = process.argv[4] ? JSON.parse(await fs.readFile(process.argv[4], "utf8")) : null;
  const total = meta.records;
  if (catalogue) assert.equal(catalogue.collections.reduce((sum, row) => sum + row.count, 0), total);
  const number = new Intl.NumberFormat("en");
  const displayTotal = number.format(total);
  const years = meta.unplacedBy.albertina.years;
  const detailsCount = Object.entries(years).reduce((sum, [year, count]) => year >= 1900 && year < 1910 ? sum + count : sum, 0);
  if (full) assert.equal(meta.coverageScope, "full-open");
  if (full && source) assert.equal(total, source.total_unique);
  const hasFullOpen = !full && Object.values(meta.providers).some(provider => Number.isSafeInteger(provider.fullOpenRecords));
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  const report = { records: total, viewport, startView: catalogue ? "Collections" : "Legacy start", localUncompressedBrowserRoute: true, runs: [] };
  try {
    for (let run = 0; run < 3; run++) {
      const page = await browser.newPage({ viewport, reducedMotion: "reduce" });
      page.setDefaultTimeout(45000);
      const errors = [];
      const resources = [];
      page.on("pageerror", error => errors.push(error.message));
      page.on("response", response => {
        if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`);
      });
      await page.route("**/*", route => localAsset(route, resources));
      const start = catalogue ? page.getByRole("region", { name: "Collection catalogue" })
        : page.locator("#start-lede", { hasText: displayTotal });
      const atlas = page.getByRole("table", { name: "Records by collection and period" });
      const heading = page.locator("#explore-title");
      const detail = page.locator(".explore-records li").first();
      const stopwatch = {};
      stopwatch.startMs = await time(() => page.goto(base), start);
      if (catalogue) assert.equal(await page.locator(".collection-row").count(), catalogue.collections.length);
      if (run === 0) await page.screenshot({ path: path.join(output, "start.png") });
      if (catalogue) {
        const explore = page.getByRole("navigation").getByRole("link", { name: "Explore", exact: true });
        const query = page.getByRole("combobox", { name: "Name, subject, phrase or identifier" });
        stopwatch.exploreMs = await time(() => explore.click(), query);
        assert.equal(new URL(page.url()).search, "?view=explore&scope=search");
        if (run === 0) await page.screenshot({ path: path.join(output, "explore.png") });
        await page.goto(base + "/?view=search");
        await query.waitFor();
        assert.equal(new URL(page.url()).search, "?view=explore&scope=search");
      }
      stopwatch.atlasMs = await time(() => page.goto(base + "/?view=explore&origin=a,l,t,x&role=d,e,a,o,p&specimens=1"), atlas);
      assert.equal(await page.locator(".count-line").innerText(), displayTotal + " records");
      if (run === 0) await page.screenshot({ path: path.join(output, "atlas.png") });
      const coverage = page.getByRole("dialog", { name: "Collection coverage" });
      stopwatch.coverageMs = await time(() => page.getByRole("button", { name: "Collection coverage" }).click(), coverage);
      const rows = new Map(await coverage.locator("tbody tr").evaluateAll(elements => elements.map(row =>
        [row.cells[0].textContent, [...row.cells].slice(1).map(cell => cell.textContent)])));
      const header = await coverage.getByRole("columnheader").allTextContents();
      assert.equal(rows.size, 35);
      for (const provider of Object.values(meta.providers)) {
        const row = rows.get(provider.name);
        assert.ok(row, provider.name);
        assert.equal(Number(row[0].replaceAll(",", "")), provider.records, provider.name);
      }
      for (const provider of source?.providers ?? []) {
        const row = rows.get(provider.provider);
        assert.ok(row, provider.provider);
        if (full || hasFullOpen) {
          assert.equal(Number(row[full ? 0 : 3].replaceAll(",", "")), provider.unique, provider.provider);
        }
      }
      assert.equal(header[1], hasFullOpen ? "Sample records" : "Records");
      if (run === 0) await page.screenshot({ path: path.join(output, "coverage.png") });
      await page.keyboard.press("Escape");
      const period = atlas.locator("[data-collection=albertina][data-interval='1900-1949']");
      stopwatch.periodMs = await time(() => period.click(), heading.filter({ hasText: "Albertina, 1900–1949" }));
      const decade = page.locator(".explore-group", { hasText: "1900–1909" }).first();
      stopwatch.decadeMs = await time(() => decade.click(), heading.filter({ hasText: /^1900–1909$/ }));
      const withoutPlace = page.locator(".explore-group", { hasText: "Without a place" }).first();
      assert.equal(await withoutPlace.locator(".explore-count").innerText(), number.format(detailsCount) + " records");
      stopwatch.detailsMs = await time(() => withoutPlace.click(), detail);
      assert.equal(await page.locator(".explore-records li").count(), Math.min(25, detailsCount));
      const firstYear = Number(await detail.locator("span.explore-date").innerText());
      assert.ok(firstYear >= 1900 && firstYear <= 1909);
      if (run === 0) await page.screenshot({ path: path.join(output, "details.png") });
      assert.deepEqual(errors, []);
      report.runs.push({ ...stopwatch, detailsCount, heading: await heading.innerText(),
        firstRecord: await detail.innerText(), requests: resources.length,
        binsIndexBytes: resources.find(([url]) => url.endsWith("/data/bins.json"))?.[1],
        detailsRequests: resources.filter(([url]) => url.startsWith("/data/explore-records/")) });
      console.log(JSON.stringify(report.runs.at(-1)));
      await page.close();
    }
    report.med = Object.fromEntries(Object.keys(report.runs[0]).filter(key => key.endsWith("Ms")).map(key =>
      [key, report.runs.map(run => run[key]).sort((a, b) => a - b)[1]]));
    console.log("Median milliseconds", report.med);
    await fs.writeFile(path.join(output, "report.json"), JSON.stringify(report, null, 2));
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
