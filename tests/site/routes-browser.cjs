/* Offline cold-entry and asynchronous view switch regression. */
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../../site");
const origin = "http://routes.test";
const ready = {
  geo: ".geo .map-grouping",
  explore: "#view .explore",
};

async function usePage(browser, check) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, reducedMotion: "reduce" });
  const requests = [];
  const errors = [];
  let fault;
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    requests.push(url.pathname);
    if (await fault?.(route, url.pathname)) return;
    if (url.pathname === "/data/workspace.json") {
      return route.fulfill({ status: 404, body: "Old export" });
    }
    const file = path.resolve(root, "." + (url.pathname === "/" ? "/index.html" : url.pathname));
    if (!file.startsWith(root + path.sep)) return route.abort();
    try {
      await route.fulfill({ path: file });
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
      await route.fulfill({ status: 404, body: "Not found" });
    }
  });
  try {
    await check(page, requests, next => { fault = next; });
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}

async function coldEntries(browser) {
  for (const [query, surface] of [["?view=map", "geo"], ["?view=cube", "geo"], ["?ansicht=liste", "explore"]]) {
    await usePage(browser, async (page, paths) => {
      await page.goto(origin + "/" + query);
      await page.locator(ready[surface]).waitFor();
      await page.waitForLoadState("networkidle");
      const got = name => paths.includes(name);
      assert.equal(got("/shared/start.js"), false);
      assert.equal(got("/shared/app.js"), true);
      assert.equal(got("/explore/index.js"), surface === "explore");
      assert.equal(got("/geo/index.js"), surface === "geo");
      assert.equal(got("/geo/cube.js"), surface === "geo");
      if (surface === "explore") {
        await page.waitForURL(url => url.searchParams.get("view") === "explore");
      }
      const files = [...new Set(paths)].filter(file => file.endsWith(".js"));
      const bytes = await Promise.all(files.map(async file => (await fs.stat(path.resolve(root, "." + file))).size));
      console.log(`${query || "/"} ${files.length} modules and ${bytes.reduce((sum, size) => sum + size, 0)} source bytes`);
    });
  }
}

async function unavailableCollections(browser) {
  for (const query of ["", "?view=collections"]) {
    await usePage(browser, async (page, paths) => {
      await page.goto(origin + "/" + query);
      const notice = page.locator("#workspace-main");
      await notice.getByRole("alert").waitFor();
      assert.equal(await notice.getByRole("alert").textContent(), "The collection catalogue could not be loaded.");
      await notice.getByRole("button", { name: "Retry", exact: true }).click();
      await notice.getByRole("alert").waitFor();
      assert.equal(paths.filter(path => path === "/data/workspace.json").length, 2);
      assert.ok(!paths.includes("/data/bins.json"));
      assert.ok(!paths.includes("/shared/start.js"));
    });
  }
}

async function migratedTimeLink(browser) {
  await usePage(browser, async (page, paths) => {
    await page.goto(origin + "/?ansicht=zeit&von=1900&bis=1909&offen=geonames-11983680&decade=1900");
    await page.locator("#drawer .rec-card").first().waitFor();
    const query = new URL(page.url()).searchParams;
    assert.equal(query.get("view"), "cube");
    assert.equal(query.get("from") ?? query.get("von"), "1900");
    assert.equal(query.get("to") ?? query.get("bis"), "1909");
    assert.ok(!paths.includes("/data/workspace.json"));
  });
}

async function lastSelectionWins(browser) {
  await usePage(browser, async (page, paths, setFault) => {
    let release;
    const delayed = new Promise(resolve => { release = resolve; });
    setFault(async (_route, pathname) => {
      if (pathname === "/explore/index.js") await delayed;
      return false;
    });
    await page.goto(origin + "/?view=map&from=1900");
    await page.locator(ready.geo).waitFor();
    const explore = page.getByRole("button", { name: "Explore", exact: true });
    await explore.focus();
    await explore.press("Enter");
    await page.getByText("Loading Explore…").waitFor();
    await page.getByRole("button", { name: "Space-time cube", exact: true }).click();
    await page.locator(ready.geo).waitFor();
    await page.waitForURL(url => url.searchParams.get("view") === "cube");
    release();
    await page.waitForLoadState("networkidle");
    assert.equal(await page.locator(ready.explore).count(), 0);
    assert.equal(await page.evaluate(() => document.activeElement.className), "scene");
    assert.equal(new URL(page.url()).searchParams.get("from"), "1900");
    await explore.click();
    await page.locator(ready.explore).waitFor();
    assert.equal(paths.filter(file => file === "/explore/index.js").length, 1);
    assert.equal(paths.filter(file => file === "/geo/cube.js").length, 1);
  });
}

async function retryFailedDependency(browser) {
  await usePage(browser, async (page, paths, setFault) => {
    let failed = false;
    setFault(async (route, pathname) => {
      if (pathname !== "/explore/atlas.js" || failed) return false;
      failed = true;
      await route.fulfill({ status: 503, body: "Unavailable" });
      return true;
    });
    await page.goto(origin + "/?view=map&from=1900&role=d,e,a,o,p");
    await page.locator(ready.geo).waitFor();
    await page.getByRole("button", { name: "Explore", exact: true }).click();
    await page.getByText("Could not load Explore.").waitFor();
    await page.getByRole("button", { name: "Retry", exact: true }).press("Enter");
    await page.locator(ready.explore).waitFor();
    assert.equal(new URL(page.url()).searchParams.get("view"), "explore");
    assert.equal(new URL(page.url()).searchParams.get("from"), "1900");
    assert.equal(new URL(page.url()).searchParams.get("role"), "d,e,a,o,p");
    assert.equal(paths.filter(file => file === "/explore/atlas.js").length, 2);
  });
}

async function readAustria(browser, index, packed) {
  let result;
  await usePage(browser, async (page, paths, setFault) => {
    if (!packed) {
      const meta = { ...index.meta };
      delete meta.detailPacks;
      setFault(async (route, pathname) => {
        if (pathname !== "/data/bins.json") return false;
        await route.fulfill({ json: { ...index, meta } });
        return true;
      });
    }
    await page.goto(origin + "/?view=map&open=gnd-4043271-3");
    const drawer = page.locator("#drawer");
    await drawer.locator(".rec-list").waitFor();
    await page.waitForLoadState("networkidle");
    assert.match(await drawer.getByRole("heading", { level: 2 }).textContent(), /Österreich/);
    assert.equal(await drawer.locator(".rec-retry").count(), 0, "Every detail request completed");
    const ids = await drawer.locator(".rec-card").evaluateAll(rows => rows.map(row => row.id));
    assert.ok(ids.length > 0 && new Set(ids).size === ids.length, "Austria shows distinct records");
    const count = await drawer.locator(".rec-meta").textContent();
    assert.match(count, new RegExp(`^${ids.length.toLocaleString("en-US")} records\\b`));

    const detailPaths = paths.filter(file => /^\/data\/(?:bins|detail-packs)\/[^/]+\.json$/.test(file));
    const sizes = await Promise.all(detailPaths.map(async file => (await fs.stat(path.resolve(root, "." + file))).size));
    const packPaths = detailPaths.filter(file => file.startsWith("/data/detail-packs/"));
    if (packed) {
      assert.ok(packPaths.includes("/data/detail-packs/" + index.meta.detailPacks));
      assert.ok(packPaths.some(file => !file.startsWith("/data/detail-packs/index-")), "The packed route loaded detail files");
    } else {
      assert.deepEqual(packPaths, [], "An index without the optional manifest uses only standalone files");
    }
    result = { ids, count, requests: detailPaths.length, bytes: sizes.reduce((sum, size) => sum + size, 0) };
  });
  return result;
}

async function austriaDetailEquivalence(browser) {
  const index = JSON.parse(await fs.readFile(path.join(root, "data/bins.json"), "utf8"));
  assert.ok(index.meta.detailPacks, "Build the current S2 site data with detail packs for this comparison");
  const packed = await readAustria(browser, index, true);
  const loose = await readAustria(browser, index, false);
  assert.equal(packed.count, loose.count);
  assert.deepEqual(packed.ids, loose.ids, "Packing preserves the complete ordered drawer result");
  assert.ok(packed.requests < loose.requests, "Packing reduces the number of detail requests");
  console.log(`Austria: ${packed.ids.length} identical ordered records, ${packed.requests} packed vs ${loose.requests} loose detail requests, ${packed.bytes} vs ${loose.bytes} raw bytes`);
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    await unavailableCollections(browser);
    await coldEntries(browser);
    await migratedTimeLink(browser);
    await lastSelectionWins(browser);
    await retryFailedDependency(browser);
    console.log("Cold entry, view switching and module retry passed");
    await austriaDetailEquivalence(browser);
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
