const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");

async function main() {
  const site = path.resolve(__dirname, "../../site");
  const server = http.createServer(async (req, res) => {
    if (req.url === "/") {
      res.setHeader("Content-Type", "text/html");
      res.end('<!doctype html><meta charset="utf-8"><main></main>');
      return;
    }
    const file = path.resolve(site, "." + req.url);
    if (!file.startsWith(site + path.sep)) {
      res.writeHead(404).end();
      return;
    }
    try {
      const body = await readFile(file);
      res.setHeader("Content-Type", "text/javascript");
      res.end(body);
    } catch {
      res.writeHead(404).end();
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  let browser;
  try {
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
    const page = await browser.newPage();
    await page.goto(`http://127.0.0.1:${server.address().port}`);
    await page.evaluate(async () => {
      const { renderExplorer, compareExplorerRows } = await import("/workspace/explorer.js");
      const missing = { id: "missing", title: "", time: null };
      const a = { id: "a", title: "Same", time: { start: 1900, end: 1902 } };
      const b = { id: "b", title: "Same", time: { start: 1900, end: 1900 } };
      for (const field of ["title", "year"]) {
        for (const direction of [1, -1]) {
          const order = [missing, b, a].sort((x, y) => compareExplorerRows(x, y, field, direction));
          if (order.map((row) => row.id).join() !== "a,b,missing") throw new Error("Unstable sort");
        }
      }
      const objects = Array.from({ length: 34 }, (_, id) => ({
        id: String(id), title: `Object ${id}`, collectionId: "c", types: ["photo"],
        time: id === 33 ? { start: 1900, end: 1902 }
          : id === 1 ? { start: 1901, end: 1901, role: "depicted" } : null,
        places: id === 33 ? [{ label: "Graz", role: "depicted" }] : []
      }));
      const quoted = { id: "quoted", title: 'Öl, "Holz"\nSeite 2', collectionId: "d", types: ["photo"] };
      const basket = new Set(["33", "quoted", "retired/id", "33"]);
      const context = {
        container: document.querySelector("main"),
        catalog: { collections: [{ id: "c", name: "Collection" }, { id: "d", name: "Other Collection" }],
          types: [{ id: "photo", label: "Photo" }] },
        objects,
        basket,
        basketObjects: [objects.at(-1), quoted],
        loadDetail: async ({ id }) => ({
          sourceUrl: "https://example.com/object",
          rawDate: "1900–1902",
          rawTypes: [{ sourceField: "dc:type", value: "Fotografie" }, { sourceField: "dc:type", value: "Unmapped" }],
          typeEvidence: [{ sourceField: "dc:type", value: "Fotografie", id: "photo", ruleId: "type-photo", provider: "*" }],
          places: [{
            label: "Graz", value: "Gratz", role: "depicted", origin: "institution", status: "asserted",
            identity: { uri: "https://example.com/identity", status: "proposed", origin: "rule", review: false }
          }],
          image: { url: id === "5" ? "https://example.com/broken" : "https://example.com/preview", rightsUrl: ({
            0: "http://creativecommons.org/publicdomain/mark/1.0/",
            1: "https://creativecommons.org/publicdomain/zero/1.0/",
            2: "https://creativecommons.org/licenses/by/4.0/",
            3: "https://creativecommons.org/licenses/by/4.0/",
            4: "https://rightsstatements.org/vocab/InC/1.0/",
            5: "https://creativecommons.org/publicdomain/mark/1.0/"
          })[id] },
          attribution: ["3", "4", "33"].includes(id) ? "Credit" : null
        }),
        mark: (ids) => ids.forEach((id) => basket.add(id)),
        unmark: (ids) => ids.forEach((id) => basket.delete(id)),
        showExplorer: (mode) => renderExplorer({ ...context, mode })
      };
      renderExplorer({ ...context, mode: "all", record: "33" });
    });
    const row = page.locator("tr[data-record-id]");
    await page.locator('tr[data-record-id="33"] + tr .ws-object-summary').waitFor();
    assert.equal(await page.getByText("Page 2 of 2").count(), 1);
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Previous" }).click();
    assert.equal(await row.count(), 30);
    await page.getByText("Filters", { exact: true }).click();
    await page.getByRole("checkbox", { name: "Depicted place" }).check();
    assert.deepEqual(await row.evaluateAll((rows) => rows.map((r) => r.dataset.recordId)), ["33"]);
    await page.getByRole("checkbox", { name: "Depicted place" }).uncheck();
    await page.getByRole("checkbox", { name: "Depicted period" }).check();
    assert.deepEqual(await row.evaluateAll((rows) => rows.map((r) => r.dataset.recordId)), ["1"]);
    await page.getByRole("checkbox", { name: "Depicted period" }).uncheck();
    await page.getByRole("spinbutton", { name: "From year" }).fill("1902");
    assert.deepEqual(await row.evaluateAll((rows) => rows.map((r) => r.dataset.recordId)), ["33"]);
    await page.getByRole("spinbutton", { name: "From year" }).fill("1903");
    assert.equal(await row.count(), 0);
    await page.getByRole("spinbutton", { name: "From year" }).clear();
    await page.getByRole("searchbox").fill("Graz");
    assert.deepEqual(await row.evaluateAll((rows) => rows.map((r) => r.dataset.recordId)), ["33"]);
    await page.getByRole("button", { name: "Object 33", exact: true }).click();
    await page.getByRole("link", { name: "Open original record" }).waitFor();
    assert.equal(await page.locator(".ws-object-metadata details[open]").count(), 0);
    assert.deepEqual(await page.locator('tr[data-record-id="33"] + tr .ws-source-types li').allTextContents(),
      ["Fotografie", "Unmapped"]);
    await page.getByText("Record evidence", { exact: true }).click();
    assert.equal(await page.getByText("type-photo", { exact: true }).count(), 1);
    assert.equal(await page.getByText("Unclassified", { exact: true }).count(), 0);
    assert.equal(await page.getByText("Gratz", { exact: true }).count(), 1);
    assert.equal(await page.getByText("proposed", { exact: true }).count(), 1);
    assert.equal(await page.locator(".ws-explorer-detail").locator("img").count(), 0);
    await page.keyboard.press("Escape");
    assert.equal(await page.getByRole("button", { name: "Object 33", exact: true }).evaluate((el) => el === document.activeElement), true);
    await page.route("https://example.com/preview", (route) => route.fulfill({
      contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>'
    }));
    await page.getByRole("searchbox").clear();
    for (const [id, allowed] of [[0, true], [1, true], [2, false], [3, true], [4, false]]) {
      await page.getByRole("button", { name: `Object ${id}`, exact: true }).click();
      const dialog = page.locator(".ws-explorer-detail");
      await dialog.getByRole("link", { name: "Open original record" }).waitFor();
      assert.equal(await dialog.locator("img").count(), Number(allowed));
      if (allowed) {
        assert.equal(await dialog.locator("figcaption").getByRole("link", { name: "Open original record" })
          .getAttribute("href"), "https://example.com/object");
        assert.equal(await dialog.getByRole("link", { name: "Open original record" }).count(), 1);
        assert.equal(await dialog.getByRole("link", { name: "Image rights" }).count(), 1);
      }
      await page.keyboard.press("Escape");
    }
    await page.route("https://example.com/broken", route => route.abort());
    await page.getByRole("button", { name: "Object 5", exact: true }).click();
    await page.getByText("Image could not be loaded.").waitFor();
    assert.equal(await page.locator(".ws-image-unavailable").count(), 1);
    await page.getByRole("link", { name: "Image rights" }).waitFor();
    await page.getByRole("link", { name: "Open original record" }).waitFor();
    await page.getByRole("button", { name: "Save to basket: Object 5" }).click();
    await page.getByRole("button", { name: "Remove from basket: Object 5" }).click();
    const disclosure = page.getByRole("button", { name: "Object 5", exact: true });
    assert.equal(await disclosure.getAttribute("aria-expanded"), "true");
    await disclosure.press("Enter");
    assert.equal(await disclosure.getAttribute("aria-expanded"), "false");
    assert.equal(await page.locator(".ws-explorer-detail").count(), 0);
    assert.equal(await page.locator(":focus").textContent(), "Object 5");
    await page.getByRole("button", { name: "Basket", exact: true }).click();
    assert.equal(await page.locator(".ws-explorer-status").textContent(), "3 saved objects, 2 collections");
    await page.getByRole("button", { name: "Object 33", exact: true }).press("Enter");
    await page.getByRole("link", { name: "Open original record" }).waitFor();
    await page.keyboard.press("Escape");
    assert.equal(await page.locator(":focus").textContent(), "Object 33");
    await page.getByRole("searchbox").fill("Object 33");
    assert.equal(await row.count(), 1);
    const [download] = await Promise.all([
      page.waitForEvent("download"), page.getByRole("button", { name: "Download CSV" }).click(),
    ]);
    assert.equal(download.suggestedFilename(), "kulturpool-basket.csv");
    assert.equal(await readFile(await download.path(), "utf8"), [
      '"Kulturpool ID","Title","Collection","Object type","Dating","Object link"',
      '"33","Object 33","Collection","Photo","1900–1902","https://kulturpool.at/objekte/33"',
      '"quoted","Öl, ""Holz""\nSeite 2","Other Collection","Photo","","https://kulturpool.at/objekte/quoted"',
      '"retired/id","","","","","https://kulturpool.at/objekte/retired%2Fid"',
      '',
    ].join("\r\n"));
    await page.getByRole("searchbox").clear();
    await page.getByRole("button", { name: "Remove from basket: Object 33" }).press("Enter");
    assert.match(await page.locator(":focus").getAttribute("aria-label"), /^Remove from basket: Öl/);
    await page.keyboard.press("Enter");
    assert.equal(await page.locator(":focus").getAttribute("aria-label"), "Remove from basket: retired/id");
    await page.getByText("Unavailable in this data release").waitFor();
    await page.keyboard.press("Enter");
    assert.equal(await row.count(), 0);
    assert.equal(await page.locator(".ws-explorer-status").textContent(), "0 saved objects, 0 collections");
    await page.getByText("Save objects in Explore to collect them here.").waitFor();
    assert.equal(await page.locator(":focus").textContent(), "Open Explore");
    await page.keyboard.press("Enter");
    assert.equal(await row.count(), 30);
    console.log("Explorer sort, pre-pagination search, details, Basket CSV, removal, and keyboard focus passed.");
  } finally {
    await browser?.close();
    server.close();
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
