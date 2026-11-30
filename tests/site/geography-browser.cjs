/* Offline geography regression. Run against the S2 export in site/data with Playwright. */
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");

const origin = "http://map.test";
const site = path.resolve(__dirname, "../../site");
const atlasFiles = /\/assets\/(burghausen|melk|wien|berlin|hamburg|regional-places)\.json$/;
const places = [
  { name: "Bezirk Melk", atlas: "melk", water: "Donau" },
  { name: "Wien", atlas: "wien", water: "Donau" },
  { name: "Berlin", atlas: "berlin", water: "Spree" },
  { name: "Hamburg", atlas: "hamburg", water: "Elbe" },
  { name: "Burghausen", atlas: "burghausen", water: "Salzach" },
];

async function search(page, name) {
  await page.getByRole("button", { name: "Search places" }).click();
  const input = page.getByRole("combobox", { name: "Search places" });
  await input.fill(name);
  await page.getByRole("option").first().waitFor();
  await input.press("ArrowDown");
  await input.press("Enter");
  await page.waitForURL(url => url.searchParams.has("place") && url.searchParams.has("window"));
}

async function checkMaps(browser, viewport) {
  const page = await browser.newPage({ viewport, reducedMotion: "reduce" });
  const errors = [];
  const loaded = new Set();
  let failAtlas = false;
  page.on("pageerror", error => errors.push(error.message));
  await page.addInitScript(() => {
    window.floorLabels = new Set();
    const { clearRect, fillText } = CanvasRenderingContext2D.prototype;
    CanvasRenderingContext2D.prototype.clearRect = function (...args) {
      if (this.canvas.closest(".scene")) window.floorLabels.clear();
      return clearRect.apply(this, args);
    };
    CanvasRenderingContext2D.prototype.fillText = function (text, ...args) {
      if (this.canvas.closest(".scene")) window.floorLabels.add(text);
      return fillText.call(this, text, ...args);
    };
  });
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    const atlas = atlasFiles.test(url.pathname);
    if (atlas && failAtlas) return route.fulfill({ status: 503, body: "Unavailable" });
    const file = path.resolve(site, "." + decodeURIComponent(url.pathname === "/" ? "/index.html" : url.pathname));
    assert.ok(file.startsWith(site + path.sep));
    await route.fulfill({ path: file });
    if (atlas) loaded.add(path.basename(file, ".json"));
  });

  const credit = page.getByRole("link", { name: "OpenFreeMap", exact: true });
  try {
    for (const { name, atlas, water } of places) {
      loaded.clear();
      await page.goto(origin + "/?view=map&role=d,e,a,o,p");
      await search(page, name);
      if (atlas === "melk") {
        await credit.waitFor();
        assert.ok(loaded.has("regional-places"));
        assert.ok(!loaded.has("melk"));
        const figure = await page.locator(".scene canvas").boundingBox();
        await page.mouse.move(figure.x + figure.width / 2, figure.y + figure.height / 2);
        for (let i = 0; i < 6; i++) {
          const previous = page.url();
          await page.mouse.wheel(0, -100);
          await page.waitForURL(url => url.href !== previous);
        }
      }
      await credit.waitFor();
      await page.waitForFunction(name => window.floorLabels.has(name), water);
      assert.ok(loaded.has(atlas));
    }

    await page.goto(origin + "/?view=cube&window=15.02,48.10,15.37,48.33");
    await credit.waitFor();
    await page.waitForFunction(() => [...window.floorLabels].some(text => text.includes("Klein-Pöchlarn")));
    const cubeLabels = await page.evaluate(() => [...window.floorLabels]);
    assert.ok(cubeLabels.every(label => !/Wien|Graz|Berlin|Hamburg/.test(label)));

    await page.goto(origin + "/?view=map&window=2.25,48.74,2.59,48.97");
    await page.locator(".scene canvas").waitFor();
    assert.ok(await credit.isHidden());

    failAtlas = true;
    const failed = page.waitForResponse(response => response.url().endsWith("/assets/melk.json") && response.status() === 503);
    await page.goto(origin + "/?view=map&window=15.02,48.10,15.37,48.33");
    await failed;
    await page.waitForFunction(() => [...window.floorLabels].some(text => text.includes("Klein-Pöchlarn")));
    assert.ok(await credit.isHidden());
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    for (const viewport of [{ width: 1280, height: 800 }, { width: 360, height: 740 }]) {
      await checkMaps(browser, viewport);
      console.log(`Offline geography passed at ${viewport.width} × ${viewport.height}`);
    }
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
