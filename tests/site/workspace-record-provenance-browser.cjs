// Run against the December S3 preview. Requests stay on the loopback server.
// node tests/site/workspace-record-provenance-browser.cjs http://127.0.0.1:8794/ [screenshots-directory]
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const root = new URL(process.argv[2] ?? "http://127.0.0.1:8794/");
const screenshots = process.argv[3];
const print = "0ed340d7-f050-477f-af4d-316be1bf9c94";
const kulm = "2b92ab29-42fc-457a-8160-b54a70981025";

async function openRecord(page, id) {
  const url = new URL(root);
  url.search = new URLSearchParams({ view: "explore", scope: "search", q: id });
  await page.goto(url.href, { waitUntil: "domcontentloaded" });
  const result = page.locator(`[data-record-id="${id}"]`);
  const opener = result.locator(".ws-search-record");
  const card = result.locator(".ws-object-card");
  assert.equal(await opener.getAttribute("aria-expanded"), "false");
  await opener.press("Enter");
  await card.waitFor();
  assert.equal(await opener.getAttribute("aria-expanded"), "true");
  return { card, opener };
}

async function capture(page, card, width, record) {
  if (!screenshots) return;
  if (width <= 360) {
    await card.locator(".ws-object-fields").evaluate(node => node.scrollIntoView({ block: "center" }));
  }
  await page.screenshot({ path: path.join(screenshots, `explore-${record}-${width}.png`) });
}

async function examine(page, width) {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const { card: image, opener } = await openRecord(page, print);
  const claims = image.locator(".ws-interpretation");
  const claim = claims.getByText("Basel", { exact: false }).filter({ hasText: "Place of creation" });
  const disputed = claim.getByRole("link", { name: "Unconfirmed link", exact: true });
  assert.equal(await disputed.getAttribute("href"), "https://sws.geonames.org/2661604/");
  assert.equal(await claim.getByRole("link", { name: "Basel", exact: true }).count(), 0);
  assert.equal(await image.getByText("Herstellungsort: Basel", { exact: false }).count(), 1);
  assert.equal(await image.getByText("Drucklegung: 1550", { exact: false }).count(), 1);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await capture(page, image, width, "print");
  await disputed.focus();
  assert.equal(await disputed.evaluate(node => document.activeElement === node), true);
  await opener.press("Enter");
  assert.equal(await opener.getAttribute("aria-expanded"), "false");
  assert.equal(await opener.evaluate(node => document.activeElement === node), true);

  const { card: cadastre } = await openRecord(page, kulm);
  const summary = cadastre.locator(".ws-object-summary");
  await summary.getByText("Catalogue date", { exact: true }).waitFor();
  await summary.getByText("Read as creation date by a rule of this tool", { exact: true }).waitFor();
  assert.equal((await summary.innerText()).split("\n").filter(value => value === "1822").length, 1);
  await summary.getByText(/1822.?1828/).first().waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await capture(page, cadastre, width, "kulm");
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    if (screenshots) await fs.mkdir(screenshots, { recursive: true });
    for (const [width, height] of [[1280, 800], [360, 740]]) {
      const page = await browser.newPage({ viewport: { width, height } });
      await page.route("**/*", route => new URL(route.request().url()).origin === root.origin
        ? route.continue() : route.abort());
      await examine(page, width);
      await page.close();
      console.log(`Explore provenance passed at ${width} × ${height}.`);
    }
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
