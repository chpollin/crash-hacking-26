// Offline browser regression for the five real DeepSeek S2 pilot records.
// Run against a promoted site export with Playwright and CHROMIUM_EXECUTABLE_PATH.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const site = path.resolve(__dirname, "../../site");
const origin = "http://s2.test";
const run = "kp:run/p12-v1-deepseek-v4.1-flash-S2-demo-f8c434af";
const vienna = "https://d-nb.info/gnd/4066009-6";
const hamburg = "https://sws.geonames.org/2911298/";
const berlin = "https://sws.geonames.org/2950159/";
const examples = [
  { id: "b6b727c6-f767-4a17-aaec-ab3ddea5d464", excerpt: "Title, Characters 46–50: “Wien”", authority: vienna, bin: "gnd-4066009-6-1840", role: "d" },
  { id: "66982f42-91b1-4a7e-9a1c-c148fa919cc3", excerpt: "Description, Characters 249–255: “Berlin”", authority: berlin, bin: "geonames-2950159-1960", role: "p" },
  { id: "387bbd33-9f8d-41c7-ae93-0c3bd8add2ae", excerpt: "Description, Characters 173–180: “Hamburg”", authority: hamburg, bin: "geonames-2911298-1970", role: "p" },
  { id: "867b5013-614e-4f5a-8313-bdf00d5634b2", excerpt: "Title, Characters 20–24: “1965”", status: "Withheld from the timeline", catalogueDate: "Undated" },
  { id: "ce6c7f59-7da3-4128-9310-87c15ec1d6d4", excerpt: "Description, Characters 111–115: “Prag”", status: "Person mentioned, Context only" },
];

async function serveCheckout(route) {
  const url = new URL(route.request().url());
  if (url.origin !== origin) return route.abort();
  const file = path.resolve(site, "." + decodeURIComponent(url.pathname === "/" ? "/index.html" : url.pathname));
  if (!file.startsWith(site + path.sep)) return route.abort();
  try {
    await route.fulfill({ path: file });
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    await route.fulfill({ status: 404 });
  }
}

async function checkPilot(browser, viewport) {
  const page = await browser.newPage({ viewport });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route("**/*", serveCheckout);
  try {
    // Publication places are a separate, initially hidden role.
    await page.goto(origin + "/?view=explore&role=d,e,a,o,p");
    await page.locator("#auswahl").waitFor({ state: "attached" });
    const source = page.getByRole("checkbox", { name: /Model suggestion/i });
    if (viewport.width === 390) await page.getByRole("button", { name: "Open filters", exact: true }).filter({ visible: true }).first().click();
    await source.waitFor();
    assert.equal(await source.isChecked(), false);
    const browse = page.getByRole("button", { name: "View model records" });
    assert.ok(await browse.isHidden());
    if (viewport.width === 390) await source.press("Space");
    else await source.click();
    await browse.click();

    const list = page.getByRole("region", { name: "Records with model suggestions" });
    const rows = list.locator("tbody tr");
    await rows.first().waitFor();
    const expectedIds = ["deepseek-s2-pilot", "deepseek-s2-extension"].flatMap(archive => {
      const sampleFile = path.resolve(__dirname, "../../pipeline/frozen", archive, "sample.jsonl");
      return fs.readFileSync(sampleFile, "utf8").trim().split(/\r?\n/).map(line => JSON.parse(line).record);
    });
    const keys = await list.locator("button[data-key]").evaluateAll(buttons => buttons.map(button => button.dataset.key));
    assert.deepEqual(keys.sort(), expectedIds.map(id => "model-" + id).sort());
    for (const sample of examples) {
      const button = list.locator('[data-key="model-' + sample.id + '"]');
      if (sample.catalogueDate) {
        const recordRow = rows.filter({ has: page.locator('[data-key="model-' + sample.id + '"]') });
        assert.equal(await recordRow.getByRole("cell").nth(1).textContent(), sample.catalogueDate);
      }
      await button.click();
      await page.waitForURL((url) => url.searchParams.get("record") === sample.id);
      const url = new URL(page.url());
      assert.equal(url.searchParams.get("evidence"), "model");
      assert.ok(!url.searchParams.has("list"));
      assert.equal(url.searchParams.get("view"), "explore");
      assert.ok(!url.searchParams.has("bin") && !url.searchParams.has("open"));
      await page.reload();
      const card = page.locator("#rec-" + sample.id);
      const evidence = card.getByRole("list", { name: "Model suggestions" });
      const claim = evidence.getByRole("listitem").filter({ hasText: sample.excerpt });
      await claim.waitFor();
      assert.equal(await claim.getAttribute("title"), "Run " + run);
      assert.match(await card.innerText(), /DeepSeek V4\.1 Flash/);
      assert.match(await claim.innerText(), /Unverified/);
      if (sample.status) assert.ok((await claim.innerText()).includes(sample.status));
      if (sample.authority) assert.equal(await claim.getByRole("link").first().getAttribute("href"), sample.authority, sample.excerpt);
      await page.getByRole("button", { name: "Close records" }).click();
      await page.locator("#drawer").waitFor({ state: "hidden" });
    }
    for (const sample of examples.filter((entry) => entry.bin)) {
      const query = new URLSearchParams({ view: "cube", origin: "l", role: sample.role, bin: sample.bin, record: sample.id });
      await page.goto(origin + "/?" + query);
      const claim = page.locator("#rec-" + sample.id + " .rec-chain");
      await claim.waitFor();
      assert.ok((await claim.innerText()).includes(sample.excerpt));
      assert.equal(await claim.getByRole("link").first().getAttribute("href"), sample.authority);
    }
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    for (const viewport of [{ width: 1280, height: 800 }, { width: 390, height: 844 }]) {
      await checkPilot(browser, viewport);
      console.log("Model pilot passed at " + viewport.width + "px.");
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
