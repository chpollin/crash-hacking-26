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

async function checkDotEncoding(page) {
  await page.goto(origin + "/?ansicht=karte");
  await page.locator(".scene canvas").waitFor();
  const frames = await page.evaluate(async () => {
    const { createCube } = await import("/geo/cube.js");
    const { ORIGINS } = await import("/shared/state.js");
    const points = [[-10, 40], [0, 45], [10, 50], [20, 50], [25, 55], [30, 55]];
    const places = Object.fromEntries(points.map(([lon, lat], key) => [key, { lon, lat, name: String(key) }]));
    const cube = createCube({ model: { places, first: 1400, last: 2000, binYears: 10 } });
    const frame = document.createElement("div");
    frame.style.cssText = "position:fixed;inset:0";
    frame.append(cube.element);
    document.body.append(frame);
    const canvas = cube.host.querySelector("canvas");
    const ctx = canvas.getContext("2d");
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    let circle = null;
    let size = [];
    const { beginPath, arc, fill, stroke } = ctx;
    ctx.beginPath = function (...args) {
      circle = null;
      return beginPath.apply(this, args);
    };
    ctx.arc = function (x, y, r, a, b, ...rest) {
      circle = { r, full: a === 0 && b === 2 * Math.PI };
      return arc.call(this, x, y, r, a, b, ...rest);
    };
    for (const [action, paint] of [["fill", fill], ["stroke", stroke]]) {
      ctx[action] = function (...args) {
        if (circle) size.push({ ...circle, action, colour: this[action + "Style"] });
        return paint.apply(this, args);
      };
    }
    const entries = [
      [1, { institution: 1 }],
      [14, { authority: 14 }],
      [14, { institution: 7, ruleLink: 7 }],
      [14, { agent: 14 }],
      [150, { institution: 150 }],
      [600, { ruleLink: 600 }],
    ];
    function draw(snap, kind) {
      const marks = entries.map(([n, mix], i) => ({
        key: String(i), place: String(i), unitKey: String(i), kind, y: 1900, n,
        o: ORIGINS.map(o => mix[o.key] ?? 0),
      }));
      cube.snapTo(snap);
      size = [];
      cube.setData({ units: marks, cells: marks, rings: [], records: [], dim: [], openBin: null });
      return size.slice();
    }
    return [draw("karte", "unit"), draw("wuerfel", "cell")];
  });
  for (const draws of frames) {
    assert.equal(draws.length, 6, "Every placement, including model-only, produces exactly one painted circle");
    assert.ok(draws.every(mark => mark.full && mark.action === "fill" && mark.colour === "#1d232b"));
    const radii = draws.map(mark => mark.r).sort((a, b) => a - b);
    assert.ok(radii[0] < radii[1] && radii[3] < radii[4] && radii[4] < radii[5]);
    assert.ok(radii[5] <= 12, "The largest marks stay suitably small");
    assert.equal(radii[1], radii[2]);
    assert.equal(radii[1], radii[3]);
  }
  assert.deepEqual(frames[0].map(mark => mark.r).sort(), frames[1].map(mark => mark.r).sort());
}

async function search(page, name) {
  await page.getByRole("button", { name: "Search places" }).click();
  const input = page.getByRole("combobox", { name: "Search places" });
  await input.fill(name);
  await page.getByRole("option").first().waitFor();
  await input.press("ArrowDown");
  await input.press("Enter");
  await page.waitForURL(url => url.searchParams.has("place") && url.searchParams.has("window"));
}

async function checkNavigation(page, viewport) {
  const home = "/?view=map&role=d,e,a,o,p&from=1900";
  await page.goto(origin + home);
  const scene = page.locator(".scene canvas");
  const back = page.getByRole("button", { name: "Back to previous extent" });
  const grouping = page.locator(".map-grouping");
  const extent = () => new URL(page.url()).searchParams.get("window");
  const waitForExtent = (value) => page.waitForURL(url => url.searchParams.get("window") === value);
  await scene.waitFor();
  assert.ok(await back.isDisabled());
  await grouping.filter({ hasText: /^Markers by country and region$/ }).waitFor();
  const map = await scene.boundingBox();
  const area = await page.locator(".geo").boundingBox();
  const label = await grouping.boundingBox();
  const controls = await page.locator(".map-tools").boundingBox();
  assert.equal(map.y, area.y, "The canvas starts at the top of the geographic view");
  assert.ok(label.y >= map.y && label.x + label.width <= controls.x);

  await search(page, "Wien");
  const searched = extent();
  assert.ok(await back.isEnabled());
  const { x, y, width, height } = await scene.boundingBox();
  await page.mouse.move(x + width / 2, y + height / 2);
  await page.mouse.down();
  await page.mouse.move(x + width / 2 + 50, y + height / 2 + 40, { steps: 8 });
  await page.mouse.up();
  await page.waitForURL(url => url.searchParams.get("window") !== searched);
  await back.focus();
  await back.press("Enter");
  await waitForExtent(searched);
  await back.press("Enter");
  await waitForExtent(null);
  assert.ok(await back.isDisabled());
  const restored = new URL(page.url());
  assert.equal(restored.searchParams.get("from"), "1900");
  assert.equal(restored.searchParams.get("role"), "d,e,a,o,p");
  assert.ok(restored.searchParams.has("place"), "Back restores only the extent");

  await page.goto(origin + home + "&window=" + searched);
  assert.ok(await back.isDisabled(), "A deep link starts its own extent history");
  if (viewport.width > 720) {
    await page.getByRole("button", { name: "Zoom in", exact: true }).click();
  } else {
    await page.locator(".scene").press("+");
  }
  await page.waitForURL(url => url.searchParams.get("window") !== searched);
  const zoomed = extent();
  await page.getByRole("button", { name: "Space-time cube", exact: true }).click();
  await page.waitForURL(url => url.searchParams.get("view") === "cube");
  assert.equal(extent(), zoomed);
  assert.equal(new URL(page.url()).searchParams.get("early"), null);
  await page.getByRole("button", { name: "Return to Europe" }).click();
  await waitForExtent(null);
  await back.click();
  await waitForExtent(zoomed);
  await back.click();
  await waitForExtent(searched);
  assert.ok(await back.isDisabled());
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
    await checkDotEncoding(page);
    await checkNavigation(page, viewport);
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
