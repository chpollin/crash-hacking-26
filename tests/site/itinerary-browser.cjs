// Usage: node tests/site/itinerary-browser.cjs [S3-preview-url]
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const origin = new URL(process.argv[2] ?? "http://127.0.0.1:8849").origin;
const coronationObject = "002759c4-a32b-4151-a002-8c444a4092fc";

async function expectItinerary(page, view, station = null) {
  await page.waitForURL(url => url.searchParams.get("view") === view
    && url.searchParams.get("case") === "charlemagne"
    && url.searchParams.get("station") === station);
  const navbar = page.getByRole("navigation", { name: "Views" });
  await navbar.getByRole("link", { name: view === "cube" ? "Space-time cube" : "Map", exact: true })
    .and(page.locator('[aria-current="page"]')).waitFor();
  await page.getByRole("heading", { name: "Charlemagne’s journey to Rome", exact: true }).waitFor();
  await page.locator(".itinerary-stage canvas").waitFor();
  assert.equal(await page.locator("iframe").count(), 0);
}

async function checkItinerary(browser, viewport) {
  const mobile = viewport.width < 600;
  const page = await browser.newPage({ viewport, isMobile: mobile, hasTouch: mobile, reducedMotion: "reduce" });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  // The sources and the collections' images can be external. The itinerary and its record must work locally.
  await page.route("**/*", route => new URL(route.request().url()).origin === origin
    ? route.continue() : route.abort());
  try {
    await page.goto(origin);
    await page.getByRole("link", {
      name: "Map the Wienbibliothek’s records on revolution, 1848", exact: true,
    }).click();
    await page.getByText("2,530 of 2,656 objects shown", { exact: true }).waitFor();
    await page.getByText("Places (39)", { exact: true }).waitFor();
    assert.equal(await page.locator("#wg-place-role").inputValue(), "publication");
    const search = new URL(page.url()).searchParams;
    assert.equal(search.get("view"), "map");
    assert.equal(search.get("searchCollection"), "wienbibliothek-im-rathaus");
    assert.equal(search.get("searchFrom"), "1848");
    assert.equal(search.get("searchTo"), "1848");
    const navbar = page.getByRole("navigation", { name: "Views" });
    await navbar.getByRole("link", { name: "Space-time cube", exact: true }).click();
    const scale = page.getByRole("complementary", { name: "Catalogue dates" });
    await scale.getByText("1848", { exact: true }).waitFor();
    assert.deepEqual(await scale.locator("li").allTextContents(), ["1848"]);
    await page.getByText("2,530 of 2,656 objects shown", { exact: true }).waitFor();
    await page.goBack();
    await page.getByText("Places (39)", { exact: true }).click();
    await page.getByRole("searchbox", { name: "Find a place" }).fill("Wien");
    await page.locator(".wg-list").getByRole("button", { name: /^Wien, .* objects$/ }).press("Enter");
    const connections = page.locator(".wg-focus .wg-connections");
    await connections.locator("summary").press("Enter");
    await connections.getByRole("button", { name: "Österreich · 167 objects", exact: true }).waitFor();
    await connections.getByRole("button", { name: "Ungarn · 22 objects", exact: true }).waitFor();
    await connections.getByRole("button", { name: "Prag · 8 objects", exact: true }).press("Enter");
    await page.waitForURL(url => url.searchParams.get("view") === "explore" && url.searchParams.get("mode") === "focus");
    await page.getByText("Focus on Wien and Prag (8 objects)", { exact: true }).waitFor();
    await page.goBack();
    await page.goBack();

    const home = page.getByRole("link", { name: "Follow Charlemagne’s journey to Rome", exact: true });
    await home.click();
    await expectItinerary(page, "map");
    await navbar.getByRole("link", { name: "Space-time cube", exact: true }).click();
    await expectItinerary(page, "cube");
    const detail = page.locator(".itinerary-detail");
    await detail.getByRole("heading", { name: "Imperial coronation", exact: true }).waitFor();
    await page.waitForFunction(() => document.querySelectorAll(".itinerary-marks button").length === 5);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);

    const list = page.locator(".itinerary-stations");
    await list.getByRole("button", { name: /^Stay in Ravenna/ }).press("Enter");
    await expectItinerary(page, "cube", "ravenna");
    await detail.getByText(/seven-day stay/i).waitFor();
    const source = detail.getByRole("link", { name: /source/i });
    assert.match(decodeURIComponent(await source.getAttribute("href")), /369b/);

    await navbar.getByRole("link", { name: "Map", exact: true }).click();
    await expectItinerary(page, "map", "ravenna");
    await page.waitForFunction(() => document.querySelectorAll(".itinerary-marks button").length === 4);
    await page.getByRole("button", { name: "Rome, 2 events", exact: true }).waitFor();
    await detail.getByRole("heading", { name: "Stay in Ravenna", exact: true }).waitFor();
    await page.locator(".itinerary-marks").getByRole("button", { name: /Ancona/i }).click();
    await expectItinerary(page, "map", "ancona");
    await detail.getByRole("heading", { name: /Ancona/i }).waitFor();
    await page.goBack();
    await expectItinerary(page, "map", "ravenna");
    await page.reload();
    await expectItinerary(page, "map", "ravenna");
    await page.goBack();
    await expectItinerary(page, "cube", "ravenna");

    await page.goto(origin + "/itinerary/charlemagne.html?view=map&station=ravenna");
    await expectItinerary(page, "map", "ravenna");
    assert.equal(new URL(page.url()).pathname, "/");
    await list.getByRole("button", { name: /^Imperial coronation/ }).click();
    await expectItinerary(page, "map");
    await detail.getByRole("link", { name: /^Fotografie der Stanze/ }).click();
    await page.waitForURL(url => url.searchParams.get("view") === "explore"
      && url.searchParams.get("record") === coronationObject);
    await page.locator(".ws-search-detail .ws-object-card").waitFor();
    await page.goBack();
    await expectItinerary(page, "map");

    await page.getByRole("link", { name: "Exit itinerary", exact: true }).click();
    await page.waitForURL(url => url.searchParams.get("view") === "map" && !url.searchParams.has("case"));
    await page.locator(".wg-summary").waitFor();
    await navbar.getByRole("link", { name: "Collections", exact: true }).click();
    const collection = "austrian-centre-for-digital-humanities";
    await page.locator('[data-key="selection-' + collection + '"]').check();
    await page.getByRole("button", { name: "Open in Explore", exact: true }).click();
    await page.waitForURL(url => url.searchParams.get("view") === "explore"
      && Object.hasOwn(JSON.parse(url.searchParams.get("work") ?? "{}").collections ?? {}, collection));
    await page.locator(".ws-search-result").first().waitFor();
    assert.equal(new URL(page.url()).searchParams.has("case"), false);
    assert.deepEqual(errors, []);
    console.log(`${viewport.width}×${viewport.height}: homepage links, native itinerary, station history, legacy link, linked object and data exit passed.`);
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
