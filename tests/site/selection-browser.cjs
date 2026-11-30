// Offline keyboard smoke against the generated S2 site. See knowledge/testing.md.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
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
  return files.flatMap((file) => file.records).map((record) => record.id).sort();
}

async function openMark(page, query, label) {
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
      await scene.press("Enter");
      return;
    }
    await scene.press("PageDown");
    announcement = await live.textContent();
  }
  assert.fail(`Could not reach ${label} among ${total} markers for ${query}`);
}

async function checkDrawer(page, expected) {
  const cards = page.locator("#drawer .rec-card");
  await cards.first().waitFor({ state: "attached" });
  const actual = await cards.evaluateAll((items) => items.map((item) => item.id.slice("rec-".length)).sort());
  assert.deepEqual(actual, expected);
}

async function checkViewport(browser, viewport, melk, burghausen) {
  const page = await browser.newPage({ viewport, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.stack));
  page.setDefaultTimeout(10000);
  try {
    await page.route("**/*", localAsset);
    await openMark(page, "view=cube", /Melk.*1900/i);
    await checkDrawer(page, melk);
    await page.waitForURL((url) => url.searchParams.get("open") === "wikidata-Q261942" && url.searchParams.get("decade") === "1900");
    await page.reload();
    await checkDrawer(page, melk);

    await openMark(page, "view=map&window=12.77,48.13,12.89,48.21", /Burghausen/i);
    await checkDrawer(page, burghausen);
    await page.keyboard.press("Escape");
    await page.locator("#drawer").waitFor({ state: "hidden" });
    await page.waitForFunction(() => document.activeElement === document.querySelector(".scene"));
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
    for (const viewport of [{ width: 1440, height: 960 }, { width: 390, height: 844 }]) {
      await checkViewport(browser, viewport, melk, burghausen);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
