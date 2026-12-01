// Usage: node tests/site/search-browser.cjs [S2-data] [S3-data]
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
const output = path.resolve(site, "../data/site/qa/search-desktop");
const origin = "http://search.test";

async function examine(browser, release, data) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const requests = [];
  const errors = [];
  let simulateFailure = false;
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (simulateFailure && url.pathname.includes("/search-terms-")) {
      return route.fulfill({ status: 503, body: "" });
    }
    const isData = url.pathname.startsWith("/data/");
    const root = isData ? data : site;
    const file = path.resolve(root, decodeURIComponent(url.pathname.slice(isData ? 6 : 1)) || "index.html");
    assert.ok(file.startsWith(root + path.sep));
    try {
      const { size } = await fs.stat(file);
      requests.push({ path: url.pathname, bytes: size });
      await route.fulfill({ path: file });
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
      await route.fulfill({ status: 404, body: "" });
    }
  });
  try {
    await page.goto(origin + "/?view=search");
    const input = page.locator("#ws-search-query");
    await input.waitFor();
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({path: path.join(output, release + "-entry.png")});
    const start = performance.now();
    const offset = requests.length;
    await input.fill("Karl der Große");
    await input.press("Enter");
    const status = page.locator(".ws-search-status");
    await page.waitForFunction(() => /record|unavailable/i.test(document.querySelector(".ws-search-status")?.textContent));
    const message = await status.innerText();
    const elapsed = Math.round(performance.now() - start);
    const assets = requests.slice(offset);
    const bytes = assets.reduce((sum, asset) => sum + asset.bytes, 0);
    console.log(JSON.stringify({release, message, elapsed, requests: assets.length, bytes}));
    assert.match(message, /^[\d,]+ records?$/);
    await page.screenshot({path: path.join(output, release + "-karl.png")});
    const first = page.locator(".ws-search-record").first();
    const title = await first.innerText();
    await first.click();
    await page.waitForURL(/view=explorer/);
    await page.goBack();
    await first.waitFor();
    assert.equal(await first.innerText(), title);
    assert.equal(await input.inputValue(), "Karl der Große");
    await input.fill("Carolus");
    await page.getByRole("option", {name: "Carolus Magnus", exact: true}).waitFor();
    await input.press("ArrowDown");
    assert.ok(await input.getAttribute("aria-activedescendant"));
    await input.press("Escape");
    assert.equal(await input.getAttribute("aria-expanded"), "false");
    await input.fill("Carolus Magnus");
    await input.press("Enter");
    await page.waitForURL(/q=Carolus/);
    await first.waitFor();
    assert.equal(await status.innerText(), message);
    await page.reload();
    await first.waitFor();
    assert.equal(await status.innerText(), message);
    const selectedDate = page.locator("select[name=date]");
    await selectedDate.selectOption("undated");
    assert.equal(await page.locator("input[name=from]").isDisabled(), true);
    await selectedDate.selectOption("");
    await first.waitFor();
    await input.fill("zzqqxxnonexistent");
    await input.press("Enter");
    await page.getByText(/No matching records/).waitFor();
    assert.equal(await page.locator(".ws-search-record").count(), 0);
    simulateFailure = true;
    await page.goto(origin + "/?view=search&q=Karl+der+Gro%C3%9Fe");
    await page.getByText(/The search index is unavailable/).waitFor();
    simulateFailure = false;
    await page.getByRole("button", {name: "Retry"}).click();
    await page.locator(".ws-search-record").first().waitFor();
    assert.equal(await status.innerText(), message);
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}

(async () => {
  await fs.mkdir(output, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_EXECUTABLE_PATH});
  try {
    await examine(browser, "S2", path.resolve(process.argv[2] ?? "site/data"));
    await examine(browser, "S3", path.resolve(process.argv[3] ?? "data/site/full-open/data"));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
