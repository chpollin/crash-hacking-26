/**
 * Drives site/date-shapes with pointer and keyboard. Expected values were counted from the S3
 * graph of 8 December 2026. Needs Playwright (NODE_PATH) and an installed Chrome.
 * Usage: node tests/site/date-shapes-browser.cjs http://127.0.0.1:18777/date-shapes/
 */
const { chromium } = require("playwright");
const U = process.argv[2];
if (!U) throw new Error("Pass the address of the served date-shapes folder");
let failed = 0;
const ok = (name, pass, got) => {
  if (!pass) failed += 1;
  console.log(pass ? "ok  " : "FAIL", name, pass ? "" : JSON.stringify(got));
};
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  const errs = []; p.on("pageerror", (e) => errs.push(String(e)));
  const text = (s) => p.locator(s).innerText();
  const ready = () => p.waitForSelector("#panels canvas");
  await p.goto(U + "?lang=de"); await ready();
  ok("opens with the example", (await text(".detail")).includes("„18. Jh.“") && (await text("#intro")).includes("1701 und 1800"), await text(".detail"));
  const box = await p.locator("#field").boundingBox();
  const at = (year, len) => [box.x + 80 + ((year - 1400) / 626) * (box.width - 90), box.y + 46 + 330 - (len / 110) * 330];
  await p.mouse.move(at(1650.5, 100)[0] + 12, at(1650.5, 100)[1]);
  ok("hover names the range", (await text("#tip")) === "1601–1700: 4.705 Objekte", await text("#tip"));
  await p.mouse.click(at(1650.5, 100)[0] + 12, at(1650.5, 100)[1]);
  ok("click opens it in the list", (await text("#frequent [aria-pressed=true]")).startsWith("1601–1700"), await text("#frequent"));
  ok("wordings shown", (await text(".detail")).includes("„17. Jahrhundert“"), await text(".detail"));
  ok("url keeps it", p.url().includes("range=2%7C1601%7C1700"), p.url());
  await p.locator("#field").focus(); await p.keyboard.press("ArrowRight");
  ok("arrow goes to the next", (await text("#frequent [aria-pressed=true]")).startsWith("1501–1600"), "");
  await p.mouse.move(box.x + 80 + ((1848 - 1400) / 626) * (box.width - 90), box.y + 46 + 330 + 26 + 40);
  ok("hover names a year", (await text("#tip")).startsWith("1848: "), await text("#tip"));
  await p.locator("#key button", { hasText: "„um“" }).click();
  ok("form filter", (await text("#frequent [aria-pressed=true]")).startsWith("um 1870–1880") && p.url().includes("form=3"), await text("#frequent"));
  ok("focus stays on the filter", await p.evaluate(() => document.activeElement.textContent.includes("„um“")), "");
  await p.keyboard.press("Enter");
  ok("filter released by keyboard", !p.url().includes("form="), p.url());
  await p.locator("#panels button", { hasText: "MAK" }).click(); await p.waitForTimeout(700);
  ok("panel opens the house", (await p.locator("#house").inputValue()).startsWith("mak") && (await text("#frequent [aria-pressed=true]")).includes("3.599"), await text("#frequent"));
  ok("page scrolled up", (await p.evaluate(() => scrollY)) < 40, await p.evaluate(() => scrollY));
  await p.reload(); await ready();
  ok("reload keeps the house", (await p.locator("#house").inputValue()).startsWith("mak"), "");
  await p.locator("#lang").click(); await ready();
  ok("language keeps the house", (await p.locator("#house").inputValue()).startsWith("mak") && (await text("h1")).startsWith("Date shapes"), p.url());
  await p.locator("#house").selectOption("ooe-landes-kultur-gmbh");
  ok("house without ranges", (await text("#frequent")).includes("No ranges"), await text("#frequent"));
  await p.locator("#more").click();
  ok("all houses", (await p.locator("#panels li").count()) === 36, await p.locator("#panels li").count());
  await p.route("**/data.json", (r) => r.fulfill({ status: 500 })); await p.goto(U);
  await p.waitForTimeout(400);
  ok("failed load says so", (await text("#intro")).includes("could not be loaded"), await text("#intro"));
  ok("no page errors", !errs.length, errs);
  await b.close();
  process.exit(failed ? 1 : 0);
})();
