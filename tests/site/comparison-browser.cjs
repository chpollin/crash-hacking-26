// Offline comparison smoke against the generated S2 site.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
const screenshots = path.resolve(site, "../data/site/qa");
const origin = "http://compare.test";
const base = origin + "/?ansicht=explore";
const direct = base + "&explore=compare&compare=albertina,graz-museum";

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

async function checkComparison(page, width) {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", localAsset);
  const shot = name => page.screenshot({ path: path.join(screenshots, `compare-${width}-${name}.png`) });
  const heading = page.getByRole("heading", { name: "Compare collections" });
  const back = page.getByRole("button", { name: "Back to comparison" });
  const table = page.locator(".compare-table");
  const period = table.getByRole("row").filter({ hasText: /^1900–1909/ });
  const albertina = period.locator("[data-key='table-1900-0']");
  const plot = page.getByRole("button", { name: /^Albertina by decade/ });
  const mark = plot.locator("[data-period='1900']");
  const readout = page.locator(".compare-series").first().locator(".compare-readout");
  const dataTable = page.locator(".compare-data summary");
  const coverage = page.getByRole("region", { name: "Missing date or place" });
  const percent = page.getByRole("checkbox", { name: "Show percentages" });

  await page.goto(base);
  await page.getByRole("button", { name: "Compare collections", exact: true }).press("Enter");
  await heading.waitFor();
  await page.goto(direct);
  await plot.waitFor();
  assert.equal(await table.isVisible(), false);
  await shot("count");
  await dataTable.click();
  assert.equal(await albertina.innerText(), "4");
  assert.equal(await table.getByRole("columnheader", { name: "Graz Museum" }).count(), 1);
  const total = Number((await table.locator("[data-key='total-0']").innerText()).replaceAll(",", ""));
  assert.ok(total > 200);
  await dataTable.click();
  assert.ok(await page.locator(".explore").evaluate(root => root.scrollWidth <= root.clientWidth));

  await percent.check();
  await page.waitForURL("**/*units=percent*");
  const peakShare = await mark.evaluate(el => parseFloat(el.style.getPropertyValue("--height")));
  assert.ok(Math.abs(peakShare - 100 * 4 / total) < 0.0001, `Expected a 4/${total} share, received ${peakShare}%`);
  await page.reload();
  await percent.waitFor();
  assert.ok(await percent.isChecked());

  const { x, y, width: barWidth, height } = await mark.boundingBox();
  if (width === 360) {
    await page.touchscreen.tap(x + barWidth / 2, y + height / 2);
    assert.match(await readout.innerText(), /1900–1909 4 records \(1.4%\)/);
    await shot("percent");
    await page.touchscreen.tap(x + barWidth / 2, y + height / 2);
  } else {
    await plot.press("Home");
    assert.match(await readout.innerText(), /1460–1469/);
    await plot.press("ArrowRight");
    assert.match(await readout.innerText(), /1470–1479/);
    await page.mouse.move(x + barWidth / 2, y + height / 2);
    assert.match(await readout.innerText(), /1900–1909 4 records \(1.4%\)/);
    await shot("percent");
    await plot.press("Enter");
  }
  await page.getByRole("heading", { name: "1900–1909", exact: true }).waitFor();
  await page.waitForURL("**/*collection=albertina&period=1900*");
  await shot("detail");
  await back.click();
  await heading.waitFor();

  const noPlace = coverage.locator("[data-key='unplaced-0']");
  assert.equal(await noPlace.innerText(), "100%");
  await noPlace.scrollIntoViewIfNeeded();
  await shot("coverage");
  await noPlace.click();
  await page.waitForURL("**/*part=without-place*");
  await page.reload();
  await back.click();
  await page.waitForURL(url => url.searchParams.get("explore") === "compare" && !url.searchParams.has("part"));
  assert.ok(await percent.isChecked());
  await page.getByLabel("Collection 2").selectOption("fahrradmuseum-ybbs");
  await page.waitForURL("**/*compare=albertina,fahrradmuseum-ybbs*");
  assert.equal(await page.getByLabel("Collection 1").locator("option[value=fahrradmuseum-ybbs]").evaluate(option => option.disabled), true);

  await page.goto(direct + "&units=percent&provider=fahrradmuseum-ybbs");
  await page.getByText("Neither collection has records that match the current filters.").waitFor();
  await shot("empty");
  await page.goto(direct + "&units=percent&provider=albertina&from=1900&to=1909");
  await dataTable.click();
  assert.equal(await albertina.innerText(), "100%");
  assert.equal(await period.getByText("N/A", { exact: true }).count(), 1);
  assert.deepEqual(errors, []);
}

(async () => {
  await fs.mkdir(screenshots, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    for (const [width, height] of [[1280, 800], [360, 740]]) {
      const page = await browser.newPage({ viewport: { width, height }, hasTouch: width === 360 });
      await checkComparison(page, width);
      await page.close();
      console.log(`Compare collections at ${width} × ${height}: count, percentage, detail, URL, scope, and empty cases passed`);
    }
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
