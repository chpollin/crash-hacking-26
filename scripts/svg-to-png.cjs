/** Turns each SVG of a directory into a PNG of its own size, with the font of the site.
 * Usage: node scripts/svg-to-png.cjs <directory> */
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

(async () => {
  const directory = path.resolve(process.argv[2]);
  const font = fs.readFileSync(path.join(__dirname, "../site/fonts/inter-latin.woff2")).toString("base64");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  for (const name of fs.readdirSync(directory).filter(file => file.endsWith(".svg"))) {
    await page.setContent(`<style>@font-face{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,${font})}body{margin:0}svg{display:block}</style>` + fs.readFileSync(path.join(directory, name), "utf8"));
    await page.evaluate(() => document.fonts.ready);
    const wide = await page.evaluate(() => [...document.querySelectorAll("text")].filter(node => node.getBBox().x + node.getBBox().width > 1860).map(node => node.textContent));
    if (wide.length) throw new Error(`${name}: text leaves the page: ${wide.join(" | ")}`);
    await page.locator("svg").screenshot({ path: path.join(directory, name.replace(/svg$/, "png")) });
  }
  await browser.close();
})();
