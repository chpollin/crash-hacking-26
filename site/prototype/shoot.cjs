// Screenshots of the three design variants for the operator's decision.
// Run from the repository root with the root served on 127.0.0.1:8772:
//   NODE_PATH=C:/Users/chris/Documents/GitHub/fancy-research-tools/node_modules node site/prototype/shoot.cjs [a b c]
const { chromium } = require("playwright");
const path = require("path");

const BASE = "http://127.0.0.1:8772/site/prototype/";
const OUT = path.resolve(__dirname, "../../data/site/design");
const NAMES = { a: "a-wuerfel-zeitwand", b: "b-karte-zeitband", c: "c-belegt-vorgeschlagen" };

async function shot(browser, key, query, viewport, file, fullPage) {
  const page = await browser.newPage({ viewport, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(`${BASE}${key}.html${query}`);
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 15000 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  const text = await page.evaluate(() => {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const out = [];
    while (w.nextNode()) {
      const t = w.currentNode.textContent.trim();
      if (t && !w.currentNode.parentElement.closest(".specimen")) out.push(t);
    }
    return out;
  });
  await page.screenshot({ path: path.join(OUT, file), fullPage });
  console.log(`${file}: horizontal overflow ${overflow}px, visible text outside specimen ${JSON.stringify(text)}, errors ${JSON.stringify(errors)}`);
  await page.close();
}

(async () => {
  const keys = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(NAMES);
  const browser = await chromium.launch({ channel: "chrome" });
  for (const k of keys) {
    const n = NAMES[k];
    await shot(browser, k, "", { width: 1280, height: 800 }, `${n}-desktop.png`, false);
    await shot(browser, k, "?detail", { width: 1280, height: 800 }, `${n}-desktop-detail.png`, false);
    await shot(browser, k, "", { width: 360, height: 740 }, `${n}-phone.png`, true);
  }
  await browser.close();
})();
