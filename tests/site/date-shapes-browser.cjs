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
  const ready = () => p.waitForSelector("#panels li");
  await p.goto(U + "?lang=de"); await ready();
  ok("opens with ranges", (await text("#finding")) === "12\u2009% der Zeiträume sind ganze Jahrhunderte.", await text("#finding"));
  ok("example with its wordings", (await text("#detail")).includes("5.682 Objekte") && (await text("#detail")).includes("„18. Jh.“"), await text("#detail"));
  ok("largest circle has a label", (await text("#labels")).includes("1770–1801"), await text("#labels"));
  ok("says what is left out", (await text("#detail .note")).includes("zusammen 53\u2009%") && (await text("#detail .note")).includes("64.832"), await text("#detail .note"));
  const box = await p.locator("#field").boundingBox();
  const x = (year) => box.x + 64 + ((year - 1400) / 626) * (box.width - 74);
  const y = (length) => box.y + 56 + 340 - (length / 110) * 340;
  await p.mouse.move(x(1650.5) + 12, y(100));
  ok("hover names the range", (await text("#tip")) === "1601–1700: 4.705 Objekte", await text("#tip"));
  await p.mouse.click(x(1650.5) + 12, y(100));
  ok("click opens it", (await text("#detail")).includes("„17. Jahrhundert“") && p.url().includes("date=2%7C1601%7C1700"), await text("#detail"));
  await p.locator("#field").focus(); await p.keyboard.press("ArrowRight");
  ok("arrow goes to the next", (await text("#detail strong")) === "1501–1600", await text("#detail"));
  await p.locator("#labels button", { hasText: "19. Jh." }).focus(); await p.keyboard.press("Enter");
  ok("label by keyboard", (await text("#detail strong")) === "1801–1900", await text("#detail"));
  ok("focus stays on the label", await p.evaluate(() => document.activeElement.textContent.startsWith("19. Jh.")), "");
  await p.locator("#key button", { hasText: "„um“" }).click();
  ok("round years with um", (await text("#finding")) === "Mit „um“ enden 51\u2009% der Jahreszahlen auf 0, ohne „um“ 10\u2009%.", await text("#finding"));
  ok("most frequent um", (await text("#detail")).includes("um 1900") && (await text("#detail")).includes("6.021"), await text("#detail"));
  ok("most um first", (await p.locator("#panels .name").first().innerText()) === "Wien Museum" && (await p.locator("#panels .n").first().innerText()) === "39\u2009%", "");
  ok("focus stays on the choice", await p.evaluate(() => document.activeElement.textContent.includes("„um“")), "");
  await p.locator("#key button", { hasText: "Tag oder Jahr" }).click();
  await p.mouse.move(x(1873), box.y + 380);
  ok("hover names a year", (await text("#tip")).startsWith("1873: ") && (await text("#tip")).includes("Jahr 4.931"), await text("#tip"));
  await p.mouse.click(x(1873), box.y + 380);
  ok("click opens the year", (await text("#detail strong")) === "1873", await text("#detail"));
  await p.locator("#key button", { hasText: "Alle Formen zusammen" }).click();
  ok("all in one picture", (await text("#finding")).startsWith("82"), await text("#finding"));
  await p.locator("#key button", { hasText: "Zeitraum" }).click();
  await p.locator("#panels button", { hasText: "MAK" }).click(); await p.waitForTimeout(800);
  ok("small plot opens the house", (await p.locator("#house").inputValue()).startsWith("mak") && (await text("#detail")).includes("3.599"), await text("#detail"));
  ok("page scrolled up", (await p.evaluate(() => scrollY)) < 40, await p.evaluate(() => scrollY));
  await p.reload(); await ready();
  ok("reload keeps the house", (await p.locator("#house").inputValue()).startsWith("mak"), "");
  await p.locator("#lang").click(); await ready();
  ok("language keeps the house", (await p.locator("#house").inputValue()).startsWith("mak") && (await text("h1")).startsWith("Date shapes"), p.url());
  await p.locator("#house").selectOption("ooe-landes-kultur-gmbh");
  ok("house without ranges", (await text("#finding")) === "No object here has a range." && !(await p.locator("#field").isVisible()), await text("#finding"));
  await p.locator("#key button", { hasText: "Day or year" }).click();
  ok("other view of that house", await p.locator("#field").isVisible(), await text("#finding"));
  await p.locator("#more").click();
  ok("all houses", (await p.locator("#panels li").count()) === 36, await p.locator("#panels li").count());
  await p.route("**/data.json", (r) => r.fulfill({ status: 500 })); await p.goto(U);
  await p.waitForTimeout(400);
  ok("failed load says so", (await text("#finding")).includes("could not be loaded"), await text("#finding"));
  ok("no page errors", !errs.length, errs);
  await b.close();
  process.exit(failed ? 1 : 0);
})();
