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
      const basket = new Set(["33"]);
      const context = {
        container: document.querySelector("main"),
        catalog: { collections: [{ id: "c", name: "Collection" }], types: [{ id: "photo", label: "Photo" }] },
        objects,
        basket,
        basketObjects: [objects.at(-1)],
        loadDetail: async ({ id }) => ({
          sourceUrl: "https://example.com/object",
          rawDate: "1900–1902",
          rawTypes: [{ sourceField: "dc:type", value: "Fotografie" }, { sourceField: "dc:type", value: "Unmapped" }],
          typeEvidence: [{ sourceField: "dc:type", value: "Fotografie", id: "photo", ruleId: "type-photo", provider: "*" }],
          places: [{
            label: "Graz", value: "Gratz", role: "depicted", origin: "institution", status: "asserted",
            identity: { uri: "https://example.com/identity", status: "proposed", origin: "rule", review: false }
          }],
          image: { url: "https://example.com/preview", rightsUrl: ({
            0: "http://creativecommons.org/publicdomain/mark/1.0/",
            1: "https://creativecommons.org/publicdomain/zero/1.0/",
            2: "https://creativecommons.org/licenses/by/4.0/",
            3: "https://creativecommons.org/licenses/by/4.0/",
            4: "https://rightsstatements.org/vocab/InC/1.0/"
          })[id] },
          attribution: ["3", "4", "33"].includes(id) ? "Credit" : null
        }),
        mark: (ids) => ids.forEach((id) => basket.add(id)),
        unmark: (ids) => ids.forEach((id) => basket.delete(id)),
        showExplorer: (mode) => renderExplorer({ ...context, mode })
      };
      context.showExplorer("all");
    });
    const row = page.locator("tr[data-record-id]");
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
    assert.equal(await page.getByText("type-photo", { exact: true }).count(), 1);
    assert.equal(await page.getByText("Undetermined type", { exact: true }).count(), 1);
    assert.equal(await page.getByText("Gratz", { exact: true }).count(), 1);
    assert.equal(await page.getByText("proposed", { exact: true }).count(), 1);
    assert.equal(await page.getByRole("dialog").locator("img").count(), 0);
    await page.keyboard.press("Escape");
    assert.equal(await page.getByRole("button", { name: "Object 33", exact: true }).evaluate((el) => el === document.activeElement), true);
    await page.route("https://example.com/preview", (route) => route.fulfill({
      contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>'
    }));
    await page.getByRole("searchbox").clear();
    for (const [id, allowed] of [[0, true], [1, true], [2, false], [3, true], [4, false]]) {
      await page.getByRole("button", { name: `Object ${id}`, exact: true }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByRole("link", { name: "Open original record" }).waitFor();
      assert.equal(await dialog.locator("img").count(), Number(allowed));
      if (allowed) {
        assert.equal(await dialog.getByRole("link", { name: "Image source" }).getAttribute("href"), "https://example.com/object");
        assert.equal(await dialog.getByRole("link", { name: "Image rights" }).count(), 1);
      }
      await page.keyboard.press("Escape");
    }
    await page.getByRole("button", { name: "Basket", exact: true }).click();
    await page.getByRole("button", { name: "Remove from basket: Object 33" }).click();
    assert.equal(await row.count(), 0);
    assert.equal(await page.locator(".ws-explorer-status").textContent(), "Basket (0 objects)");
    console.log("Explorer sort, pre-pagination search, details, and empty basket passed.");
  } finally {
    await browser?.close();
    server.close();
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
