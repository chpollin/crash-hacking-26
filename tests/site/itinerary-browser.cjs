// Usage: node tests/site/itinerary-browser.cjs [S3-preview-url]
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const site = new URL(process.argv[2] ?? "http://127.0.0.1:8849/");
const coronationObject = "002759c4-a32b-4151-a002-8c444a4092fc";

async function expectItinerary(page, view, station = null) {
  await page.waitForURL(url => url.searchParams.get("view") === view
    && url.searchParams.get("case") === "charlemagne"
    && url.searchParams.get("station") === station);
  // On a phone the links stay in a closed menu.
  const navbar = page.locator("#workspace-nav");
  await navbar.getByRole("link", { name: view === "cube" ? "Space-time cube" : "Map", exact: true, includeHidden: true })
    .and(page.locator('[aria-current="page"]')).waitFor({ state: "attached" });
  await page.locator(".wg-summary").getByText("Charlemagne’s journey to Rome", { exact: true }).waitFor();
  await page.locator(".wg-stage .wg-scene canvas").waitFor();
  await page.getByRole("group", { name: "Camera controls" }).waitFor();
  assert.equal(await page.locator("iframe").count(), 0);
}

async function plottedStations(canvas) {
  return canvas.evaluate(element => {
    const found = {};
    const box = element.getBoundingClientRect();
    for (let y = 2; y < element.clientHeight; y += 3) {
      for (let x = 2; x < element.clientWidth; x += 3) {
        element.dispatchEvent(new PointerEvent("pointermove", {
          clientX: x + box.left,
          clientY: y + box.top,
          pointerType: "mouse",
        }));
        const tip = document.querySelector(".wg-tooltip:not([hidden]) strong")?.textContent;
        if (tip && !Object.hasOwn(found, tip)) found[tip] = { x, y };
      }
    }
    return found;
  });
}

async function checkItinerary(browser, viewport) {
  const mobile = viewport.width < 600;
  const page = await browser.newPage({ viewport, isMobile: mobile, hasTouch: mobile, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  // The sources and the collections' images can be external. The itinerary and its record must work locally.
  await page.route("**/*", route => new URL(route.request().url()).origin === site.origin
    ? route.continue() : route.abort());
  try {
    await page.goto(new URL("?view=map&scope=search&q=Revolution&searchCollection=wienbibliothek-im-rathaus&searchFrom=1848&searchTo=1848&searchPlaceRole=publication", site).href);
    const coverage = page.locator(".wg-coverage").getByText(/of 2,656 objects/);
    await coverage.waitFor();
    const drawn = await coverage.innerText();
    assert.equal(await page.locator(".wg-map-search").isVisible(), false);
    const activeRoles = page.getByRole("group", { name: "Place roles" }).locator("input:checked");
    assert.deepEqual(await activeRoles.evaluateAll(inputs => inputs.map(input => input.dataset.geographyControl)), ["role-publication"]);
    const search = new URL(page.url()).searchParams;
    assert.equal(search.get("view"), "map");
    assert.equal(search.get("searchCollection"), "wienbibliothek-im-rathaus");
    assert.equal(search.get("searchFrom"), "1848");
    assert.equal(search.get("searchTo"), "1848");
    const navbar = page.locator("#workspace-nav");
    // On a phone the views unfold from one button.
    const goTo = async name => {
      if (mobile) await page.getByRole("button", { name: /^Menu/ }).click();
      await navbar.getByRole("link", { name, exact: true }).click();
      assert.equal(await navbar.isVisible(), !mobile);
    };
    await goTo("Space-time cube");
    const scale = page.getByRole("complementary", { name: "Catalogue dates" });
    await scale.getByText("1848", { exact: true }).waitFor();
    assert.deepEqual(await scale.locator("li").allTextContents(), ["1848"]);
    await coverage.waitFor();
    assert.equal((await coverage.innerText()).split(" ")[0], drawn.split(" ")[0]);
    await page.goBack();
    await page.locator(".wg-legend summary").click();
    await page.getByRole("button", { name: "Find a place" }).click();
    await page.getByRole("searchbox", { name: "Find a place" }).fill("Wien");
    await page.locator(".wg-list").getByRole("button", { name: /^Wien, .* objects$/ }).press("Enter");
    const connections = page.locator(".wg-focus .wg-connections");
    // These counts belong to the build that draws 2,530 objects. Without its coordinates the other places are missing.
    if (drawn.startsWith("2,530 ")) {
      await connections.locator("summary").press("Enter");
      await connections.getByRole("button", { name: "Österreich, 167 objects", exact: true }).waitFor();
      await connections.getByRole("button", { name: "Ungarn, 22 objects", exact: true }).waitFor();
      await connections.getByRole("button", { name: "Prag, 8 objects", exact: true }).press("Enter");
      await page.waitForURL(url => url.searchParams.get("view") === "explore" && url.searchParams.get("mode") === "focus");
      await page.getByText("Focus on Wien and Prag (8 objects)", { exact: true }).waitFor();
    } else console.log("Skipped the shared records of Wien, because this build draws " + drawn);

    await page.goto(new URL("?view=map&case=charlemagne", site).href);
    await expectItinerary(page, "map");
    await goTo("Space-time cube");
    await expectItinerary(page, "cube");
    const detail = page.locator(".wg-focus");
    await detail.getByRole("heading", { name: "Imperial coronation", exact: true }).waitFor();
    await detail.locator("img").evaluate(image => image.decode());
    await page.getByRole("complementary", { name: "Historical dates" }).waitFor();
    assert.deepEqual(await page.locator(".wg-time-axis li").allTextContents(), ["25 Dec", "1 Nov", "1 Oct", "1 Sept", "1 Aug"]);
    assert.equal(await page.locator(".wg-role-legend").count(), 0);
    const chart = page.locator(".wg-scene");
    const canvas = chart.locator("canvas");
    await canvas.scrollIntoViewIfNeeded();
    assert.deepEqual(Object.keys(await plottedStations(canvas)).map(label => label.split(",")[0]).sort(), [
      "Arrival in Rome", "Assembly at Mainz", "Imperial coronation", "Parting at Ancona", "Stay in Ravenna",
    ]);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);

    const picker = page.getByRole("combobox", { name: "Station" });
    assert.equal(await picker.locator('option[value]:not([value=""])').count(), 5);
    await picker.selectOption("ravenna");
    await expectItinerary(page, "cube", "ravenna");
    await detail.getByText(/seven-day stay/i).waitFor();
    const source = detail.getByRole("link", { name: /source/i });
    assert.match(decodeURIComponent(await source.getAttribute("href")), /369b/);

    await goTo("Map");
    await expectItinerary(page, "map", "ravenna");
    assert.equal(await page.locator(".wg-time-axis").count(), 0);
    await detail.getByRole("heading", { name: "Stay in Ravenna", exact: true }).waitFor();
    await canvas.scrollIntoViewIfNeeded();
    const marks = await plottedStations(canvas);
    assert.deepEqual(Object.keys(marks).sort(), ["Ancona, 1 event", "Mainz, 1 event", "Ravenna, 1 event", "Rome, 2 events"]);
    await canvas.click({ position: marks["Rome, 2 events"] });
    await expectItinerary(page, "map", "rome-arrival");
    await detail.getByRole("button", { name: "Imperial coronation", exact: true }).waitFor();
    await page.goBack();
    await expectItinerary(page, "map", "ravenna");
    await chart.focus();
    for (let i = 0; i < 3; i += 1) await chart.press("PageDown");
    await chart.press("Enter");
    await expectItinerary(page, "map", "ancona");
    await detail.getByRole("heading", { name: /Ancona/i }).waitFor();
    await page.goBack();
    await expectItinerary(page, "map", "ravenna");
    await page.reload();
    await expectItinerary(page, "map", "ravenna");
    await page.goBack();
    await expectItinerary(page, "cube", "ravenna");

    await page.goto(new URL("itinerary/charlemagne.html?view=map&station=ravenna", site).href);
    await expectItinerary(page, "map", "ravenna");
    assert.equal(new URL(page.url()).pathname, site.pathname);
    await picker.selectOption("coronation");
    await expectItinerary(page, "map");
    await detail.getByRole("link", { name: /^Fotografie der Stanze/ }).click();
    await page.waitForURL(url => url.searchParams.get("view") === "explore"
      && url.searchParams.get("record") === coronationObject);
    await page.locator(".ws-search-detail .ws-object-card").waitFor();
    await page.goBack();
    await expectItinerary(page, "map");

    await detail.getByRole("button", { name: "Close", exact: true }).press("Escape");
    await expectItinerary(page, "map", "none");
    assert.equal(await detail.isVisible(), false);
    await page.reload();
    assert.equal(await detail.isVisible(), false);
    await page.goBack();
    await expectItinerary(page, "map");

    await page.getByRole("link", { name: "Choose collections", exact: true }).click();
    await page.waitForURL(url => url.searchParams.get("view") === "collections" && !url.searchParams.has("case"));
    const collection = "austrian-centre-for-digital-humanities";
    await page.locator('[data-key="selection-' + collection + '"]').check();
    await page.getByRole("button", { name: "Open in Explore", exact: true }).click();
    await page.waitForURL(url => url.searchParams.get("view") === "explore"
      && Object.hasOwn(JSON.parse(url.searchParams.get("work") ?? "{}").collections ?? {}, collection));
    await page.locator(".ws-search-result").first().waitFor();
    assert.equal(new URL(page.url()).searchParams.has("case"), false);
    await page.goto(new URL("?view=map&scope=search&q=Revolution&searchCollection=wienbibliothek-im-rathaus&searchFrom=1848&searchTo=1848&searchPlaceRole=publication", site).href);
    await goTo("Collections");
    await page.locator('[data-key="selection-' + collection + '"]').check();
    const explore = navbar.getByRole("link", { name: "Explore", exact: true, includeHidden: true });
    const href = new URL(await explore.getAttribute("href"), site);
    assert.equal(href.searchParams.get("scope"), "collections");
    assert.deepEqual(JSON.parse(href.searchParams.get("work")).collections, { [collection]: null });
    for (const key of ["q", "searchCollection", "searchFrom", "searchTo", "searchPlaceRole"]) {
      assert.equal(href.searchParams.has(key), false);
    }
    if (mobile) await page.getByRole("button", { name: "Open in Explore", exact: true }).click();
    else await explore.click();
    await page.waitForURL(href.href);
    await page.locator(".ws-search-result").first().waitFor();
    assert.equal(await page.locator(".ws-search-result").count(), 5);
    await page.reload();
    await page.locator(".ws-search-result").first().waitFor();
    assert.equal(await page.locator(".ws-search-result").count(), 5);
    assert.deepEqual(errors, []);
    console.log(`${viewport.width}×${viewport.height}: search link, native itinerary, station history, legacy link, linked object and data exit passed.`);
  } catch (error) {
    console.error(page.url(), await page.locator("#workspace-main").innerText().then(text => text.slice(0, 500)));
    throw error;
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    for (const viewport of [{ width: 1280, height: 800 }, { width: 360, height: 740 }]) {
      await checkItinerary(browser, viewport);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
