/**
 * Drives site/houses with pointer and keyboard. Expected values are recounted here from
 * data.json, without the code of the page. Needs Playwright (NODE_PATH) and an installed Chrome.
 * Usage: node tests/site/houses-browser.cjs http://127.0.0.1:18777/houses/
 */
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const U = process.argv[2];
if (!U) throw new Error("Pass the address of the served houses folder");
const H = JSON.parse(fs.readFileSync(path.join(__dirname, "../../site/houses/data.json"), "utf8")).houses;
const N = H.reduce((s, h) => s + h.n, 0);
const both = (h, mask) => h.combos.reduce((s, n, k) => ((k & mask) === mask ? s + n : s), 0);
let failed = 0;
const ok = (name, pass, got) => {
  if (!pass) failed += 1;
  console.log(pass ? "ok  " : "FAIL", name, pass ? "" : JSON.stringify(got));
};
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  const errs = [];
  p.on("pageerror", (e) => errs.push(String(e)));
  const text = (s) => p.locator(s).innerText();
  const ready = () => p.waitForSelector("[data-ready]");
  const settle = () => p.waitForTimeout(850);
  const counts = async () => (await p.locator("#columns .count").allInnerTexts()).map(Number);
  const press = (name) => p.locator("#key button", { hasText: name }).click();
  const same = (a, c) => JSON.stringify(a) === JSON.stringify(c);
  await p.goto(U + "?lang=de");
  await ready();
  const answered = [0, 0, 0, 0, 0];
  for (const h of H) answered[[1, 2, 4, 8].filter((m) => both(h, m) * 2 >= h.n).length] += 1;
  ok("columns by answered questions", same(await counts(), answered), await counts());
  ok("every house is drawn", (await p.locator(".square:not(.away)").count()) === H.length + 1 || (await p.locator("#figure .square:not(.away)").count()) === H.length, "");
  const by = [0, 0, 0, 0, 0];
  for (const h of H) h.combos.forEach((n, k) => { by[k.toString(2).replaceAll("0", "").length] += n; });
  const shares = (await p.locator("#columns .of").allInnerTexts()).map((s) => parseInt(s, 10));
  ok("objects by answered questions", same(shares, by.map((n) => Math.round((n / N) * 100))), shares);
  ok("heading names the largest column", (await text("#question")) === `${answered[2]} von 178 Häusern beantworten bei den meisten Objekten zwei der vier Fragen`, await text("#question"));
  await press("Wo");
  await press("Wann");
  await settle();
  const share = Math.round((H.reduce((s, h) => s + both(h, 12), 0) / N) * 100);
  ok("heading gives the joint share", (await text("#question")) === `Wo und Wann zugleich: ${share}\u202f% aller Objekte`, await text("#question"));
  ok("houses without both", (await counts())[0] === H.filter((h) => !both(h, 12)).length, await counts());
  ok("focus stays on the question", await p.evaluate(() => document.activeElement.textContent.includes("Wann")), "");
  ok("no check with two questions", !(await p.locator("#checks").isVisible()), "");
  await press("Wann");
  await p.locator("#checks button", { hasText: "Ist gesagt" }).click();
  await settle();
  const silent = H.filter((h) => { const m = h.answers.where.meanings; return m[2] > 0 && m[2] === Math.max(...m); }).length;
  ok("places without a stated role", (await counts())[1] === silent, await counts());
  const open = H.reduce((s, h) => s + h.answers.where.meanings[2], 0);
  ok("objects whose place is unexplained", (await p.locator("#columns .of").nth(1).innerText()).startsWith(`${Math.round((open / N) * 100)}\u202f%`), await p.locator("#columns").innerText());
  const placed = H.reduce((n, h) => n + h.answers.where.states[0], 0);
  ok("heading gives the unexplained places", (await text("#question")) === `Wo: Bei ${Math.round((open / placed) * 100)}\u202f% der Angaben ist nicht gesagt, was gemeint ist`, await text("#question"));
  await p.goto(`${U}?lang=de&house=museum-horn`);
  await settle();
  ok("shared route is named", (await text("#panel")).includes("gemeinsam mit 49 anderen Häusern geliefert"), await text("#panel"));
  await p.goBack();
  await settle();
  ok("address holds the view", p.url().includes("ask=where&check=meaning"), p.url());
  await p.reload();
  await ready();
  ok("reload keeps the view", (await counts())[1] === silent, await counts());
  const spot = async (id) => p.evaluate((at) => {
    const all = [...document.querySelectorAll("#figure .square")];
    const m = new DOMMatrix(getComputedStyle(all[at]).transform);
    const box = document.getElementById("figure").getBoundingClientRect();
    const side = parseFloat(getComputedStyle(all[at].querySelector(".frame")).width);
    return [box.left + m.e + side / 2, box.top + m.f + side / 2];
  }, H.findIndex((h) => h.id.startsWith(id)));
  const [x, y] = await spot("albertina");
  await p.mouse.move(x, y);
  ok("hover names the house", (await text("#tip")).startsWith("Albertina, "), await text("#tip"));
  await p.mouse.click(x, y);
  ok("click opens it", (await p.locator("#house").inputValue()) === "albertina" && p.url().includes("house=albertina"), p.url());
  await p.locator("#figure").focus();
  await p.keyboard.press("ArrowUp");
  ok("arrow goes to a neighbour", (await p.locator("#house").inputValue()) !== "albertina", "");
  await p.locator("#house").selectOption("mak-museum-fuer-angewandte-kunst-wien");
  const mak = H.find((h) => h.id.startsWith("mak-"));
  ok("panel counts the house", (await text("#panel")).replace(/\s/g, "").includes(`${mak.n}Objekte`), await text("#panel"));
  await press("Wo");
  await press("Was");
  ok("no check of meaning for What", (await p.locator("#checks button").count()) === 3, await text("#checks"));
  await p.locator("#checks button", { hasText: "verknüpft" }).click();
  await settle();
  const w = H.map((h) => h.answers.what);
  const link = [w.filter((a) => !a.states[0]), w.filter((a) => a.states[0] && !a.linked), w.filter((a) => a.linked && a.linked < a.states[0]), w.filter((a) => a.linked && a.linked === a.states[0])];
  ok("houses by linking", same(await counts(), link.map((l) => l.length)), await counts());
  await p.locator("#checks button", { hasText: "geschrieben" }).click();
  await p.locator("#house").selectOption("wien-museum");
  const href = await p.locator("#panel .quote").first().getAttribute("href");
  ok("example leads to the record", /^https:\/\/kulturpool\.at\/objekte\/[0-9a-f-]{36}$/.test(href), href);
  await p.locator("#kind").selectOption("museum");
  await settle();
  const museums = H.filter((h) => h.kind === "museum").length;
  ok("only museums", (await counts()).reduce((a, c) => a + c, 0) === museums, await counts());
  await p.locator("#lang").click();
  await ready();
  ok("language keeps the view", (await text("#question")).startsWith("What: ") && (await text("#question")).includes("most frequent form") && (await p.locator("#kind").inputValue()) === "museum", await text("#question"));
  ok("no errors", !errs.length, errs);

  const still = await b.newPage({ reducedMotion: "reduce" });
  await still.goto(U);
  await still.waitForSelector("[data-ready]");
  ok("reduced motion", (await still.locator(".square").first().evaluate((e) => getComputedStyle(e).transitionDuration)) === "0s", "");
  await still.route("**/data.json", (route) => route.abort());
  await still.reload();
  await still.waitForFunction(() => document.getElementById("question").textContent);
  ok("failed load is said", (await still.locator("#question").innerText()).startsWith("The data could not"), "");

  const phone = await b.newPage({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true });
  for (const q of ["", "&ask=when&check=form", "&ask=who&check=form", "&ask=where,when"]) {
    await phone.goto(`${U}?lang=de${q}`);
    await phone.waitForSelector("[data-ready]");
    const w = await phone.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    ok(`phone fits ${q || "start"}`, w[0] <= w[1], w);
  }
  await b.close();
  console.log(failed ? `${failed} failed` : "all passed");
  process.exit(failed ? 1 : 0);
})();
