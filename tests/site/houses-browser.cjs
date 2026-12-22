/**
 * Drives the Institutions view (site/houses) in the workspace with pointer and keyboard. Expected values are recounted here from
 * data.json, without the code of the page. Needs Playwright (NODE_PATH) and an installed Chrome.
 * Serve a build with scripts/preview_local.py, because the view links into its cube.
 * Usage: node tests/site/houses-browser.cjs http://127.0.0.1:5198/
 */
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
if (!process.argv[2]) throw new Error("Pass the address of the served workspace");
const U = new URL("?view=institutions", process.argv[2]).href;
const H = JSON.parse(fs.readFileSync(path.join(__dirname, "../../site/houses/data.json"), "utf8")).houses;
const both = (h, mask) => h.combos.reduce((s, n, k) => ((k & mask) === mask ? s + n : s), 0);
const house = (id) => H.find((h) => h.id.startsWith(id));
const steps = (mask) => {
  const parts = H.map((h) => both(h, mask) / h.n);
  return [parts.filter((p) => p === 0), parts.filter((p) => p > 0 && p < 0.5), parts.filter((p) => p >= 0.5 && p < 0.95), parts.filter((p) => p >= 0.95)].map((l) => l.length);
};
let failed = 0;
const ok = (name, pass, got) => {
  if (!pass) failed += 1;
  console.log(pass ? "ok  " : "FAIL", name, pass ? "" : JSON.stringify(got));
};
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  // The pictures come from the institutions. The test asks none of them.
  const open = async (options) => {
    const page = await b.newPage(options);
    const own = new URL(U).origin;
    await page.route((url) => url.origin !== own, (route) => route.abort());
    return page;
  };
  const p = await open({ viewport: { width: 1280, height: 800 } });
  const errs = [];
  p.on("pageerror", (e) => errs.push(String(e)));
  const text = (s) => p.locator(s).innerText();
  const ready = () => p.waitForSelector("[data-ready]");
  const settle = () => p.waitForTimeout(850);
  const counts = async () => (await p.locator("#columns .count").allInnerTexts()).map(Number);
  const press = (key) => p.locator(`.lines [data-key="${key}"]`).click();
  const same = (a, c) => JSON.stringify(a) === JSON.stringify(c);
  await p.goto(U + "&lang=de");
  await ready();
  ok("one square per house", (await p.locator("#figure .square:not(.away)").count()) === H.length, "");
  ok("start asks for the place", same(await counts(), steps(4)), await counts());
  ok("heading names the largest column", (await text("#question")) === `${steps(4)[0]} von 178 Häusern nennen in Kulturpool nie einen Ort`, await text("#question"));
  const lines = await p.locator(".lines .value").allInnerTexts();
  const first = house("albertina").typical.values.map((v) => (v === null ? "nicht angegeben" : `„${v}“`));
  ok("card shows the record", same(lines, [...first, "der Ort fehlt"]), lines);
  ok("title leads to the record", (await p.locator("#card h3 a").getAttribute("href")) === `https://kulturpool.at/objekte/${house("albertina").typical.id}`, "");
  ok("image that does not come is said", (await text("#card figure")).trim() === "Das Bild lädt nicht", await text("#card figure"));
  ok("navigation is German here", (await text("#workspace-nav")).includes("Sammlungen"), await text("#workspace-nav"));
  for (const [key, mask, word] of [["what", 1, "eine Objektart"], ["who", 2, "eine Person oder Firma"], ["when", 8, "eine Zeit"], ["where-when", 12, "Ort und Zeit zugleich"]]) {
    await press(key);
    await settle();
    ok(`${key}: columns`, same(await counts(), steps(mask)), await counts());
    const most = steps(mask).indexOf(Math.max(...steps(mask)));
    const amount = ["in Kulturpool nie", "bei weniger als der Hälfte der Objekte", "bei mindestens der Hälfte der Objekte", "bei fast allen Objekten"][most];
    ok(`${key}: heading`, (await text("#question")) === `${steps(mask)[most]} von 178 Häusern nennen ${amount} ${word}`, await text("#question"));
    ok(`${key}: hollow squares`, (await p.locator(".square.hollow").count()) === steps(mask)[0], "");
  }
  ok("focus stays on the line", await p.evaluate(() => document.activeElement.dataset.key === "where-when"), "");
  ok("nothing closer for two questions", !(await p.locator("#checks").isVisible()), "");
  await press("where");
  await p.locator("#checks [data-key=meaning]").click();
  ok("focus stays on the check", await p.evaluate(() => document.activeElement.dataset.key === "meaning"), "");
  await settle();
  const silent = H.filter((h) => { const m = h.answers.where.meanings; return m[2] > 0 && m[2] === Math.max(...m); }).length;
  ok("places without a stated role", (await counts())[1] === silent, await counts());
  ok("heading gives the houses with unexplained places", (await text("#question")) === `${silent} von 178 Häusern nennen Orte, erklären sie aber meist nicht`, await text("#question"));
  await p.locator("#house").selectOption(house("mak-museum").id);
  const mak = house("mak-museum").answers.where;
  const most = Math.max(...mak.meanings);
  ok("the outlined house gives the share of its meaning", (await text("#outlined")).includes(`${Math.round((most / mak.states[0]) * 100)}\u202f% seiner Orte`), await text("#outlined"));
  await p.locator("#house").selectOption("museum-horn");
  ok("shared route is named", (await text("#details")).includes("Gemeinsam mit 49 anderen Häusern geliefert"), await text("#details"));
  ok("address holds the view", p.url().includes("check=meaning&house=museum-horn"), p.url());
  await p.reload();
  await ready();
  ok("reload keeps the view", (await counts())[1] === silent && (await p.locator("#house").inputValue()) === "museum-horn", await counts());
  const spot = async (id) => p.evaluate((at) => {
    const box = document.querySelectorAll("#figure .square")[at].getBoundingClientRect();
    return [box.left + box.width / 2, box.top + box.height / 2];
  }, H.findIndex((h) => h.id.startsWith(id)));
  await p.goto(U + "&lang=de");
  await ready();
  await settle();
  const [x, y] = await spot("graz-museum");
  await p.mouse.move(x, y);
  ok("hover names the house", (await text("#tip")).startsWith("Graz Museum, "), await text("#tip"));
  await p.mouse.click(x, y);
  ok("click opens its object", (await text("#card h3")) === house("graz-museum").typical.title && p.url().includes("house=graz-museum"), p.url());
  const part = both(house("graz-museum"), 4) / house("graz-museum").n;
  ok("the outlined house is named with its share", (await text("#outlined")) === `Umrandet ist Graz Museum: Ort bei ${Math.round(part * 100)}\u202f% von ${house("graz-museum").n.toLocaleString("de-AT")} Objekten.`, await text("#outlined"));
  const top = H.filter((h) => !both(h, 4)).sort((a, c) => c.n - a.n)[0];
  await p.locator("#columns .named button").first().click();
  ok("a named house opens", (await p.locator("#house").inputValue()) === top.id && (await text("#outlined")).includes("Ort bei keinem von"), await text("#outlined"));
  await p.locator("#figure").focus();
  await p.keyboard.press("ArrowUp");
  ok("arrow goes to a neighbour", (await p.locator("#house").inputValue()) !== "graz-museum", "");
  await press("what");
  ok("no check of meaning for What", (await p.locator("#checks button").count()) === 3, "");
  await p.locator("#checks [data-key=link]").click();
  await settle();
  const w = H.map((h) => h.answers.what);
  const link = [w.filter((a) => !a.states[0]), w.filter((a) => a.states[0] && !a.linked), w.filter((a) => a.linked && a.linked < a.states[0]), w.filter((a) => a.linked && a.linked === a.states[0])];
  ok("houses by linking", same(await counts(), link.map((l) => l.length)), await counts());
  await p.locator("#checks [data-key=form]").click();
  await p.locator("#house").selectOption("wien-museum");
  const href = await p.locator("#details .quote").first().getAttribute("href");
  ok("example leads to the record", /^https:\/\/kulturpool\.at\/objekte\/[0-9a-f-]{36}$/.test(href), href);
  ok("no image where the museum refuses it", (await text("#card figure")).trim() === "Hier ohne Bild", await text("#card figure"));
  await p.locator("#lang").click();
  await ready();
  ok("language keeps the view", (await text("#question")).includes(" is the most frequent form at ") && (await p.locator("#house").inputValue()) === "wien-museum", await text("#question"));
  ok("navigation is English again", (await text("#workspace-nav")).includes("Collections"), await text("#workspace-nav"));
  await p.locator("#lang").click();
  await ready();
  await p.locator("#workspace-nav a").nth(1).click();
  await p.waitForURL(/view=explore/);
  await p.locator("#workspace-nav a").last().click();
  await ready();
  ok("the chosen language survives another view", (await p.locator(".houses").getAttribute("lang")) === "de" && (await text("#workspace-nav")).includes("Sammlungen"), p.url());
  await p.locator("#lang").click();
  await ready();
  for (const [ask, key] of [["who-where-when", "where-when"], ["what-who", "what"], ["nonsense", "where"]]) {
    await p.goto(`${U}&ask=${ask}&house=all&show=museum`);
    await ready();
    ok(`older address ${ask}`, (await p.locator('.lines [aria-pressed="true"]').getAttribute("data-key")) === key && (await p.locator("#house").inputValue()) === "albertina", "");
  }
  ok("no errors", !errs.length, errs);

  const still = await open({ reducedMotion: "reduce" });
  await still.goto(U);
  await still.waitForSelector("[data-ready]");
  ok("reduced motion", (await still.locator(".square").first().evaluate((e) => getComputedStyle(e).transitionDuration)) === "0s", "");
  await still.route("**/houses/data.json", (route) => route.abort());
  await still.reload();
  ok("failed load is said", (await still.getByRole("alert").innerText()) === "Institutions could not be loaded.", "");
  await still.unroute("**/houses/data.json");
  await still.getByRole("button", { name: "Retry" }).click();
  await still.waitForSelector("[data-ready]");
  ok("retry loads it", (await still.locator("#columns .count").count()) === 4, "");

  const w3 = await open({ viewport: { width: 1280, height: 800 } });
  await w3.goto(U + "&lang=en&ask=where-when");
  await w3.waitForSelector("[data-ready]");
  const { collections } = await w3.evaluate(() => fetch("data/workspace.json").then((r) => r.json()));
  const wayOf = async (id) => { await w3.locator("#house").selectOption(id); return w3.locator("#way").innerText(); };
  const has = (h) => both(h, 12) > 0;
  const cubeOf = (h) => collections.find((c) => c.id === h.id);
  const empty = H.find((h) => has(h) && cubeOf(h)?.cube === 0);
  const closed = H.find((h) => has(h) && !cubeOf(h));
  const without = H.find((h) => !has(h));
  const drawn = H.filter((h) => has(h) && cubeOf(h)?.cube).sort((a, c) => cubeOf(a).count - cubeOf(c).count)[0];
  ok("house without place and time", (await wayOf(without.id)).includes("cannot show this institution"), await wayOf(without.id));
  if (empty) ok("missing coordinates are said", (await wayOf(empty.id)).includes("not yet added the coordinates"), await wayOf(empty.id));
  ok("house without open objects", (await wayOf(closed.id)).includes("is not in the space-time cube"), await wayOf(closed.id));
  if (drawn) {
    const { cube, count } = cubeOf(drawn);
    ok("cube names its objects", (await wayOf(drawn.id)).startsWith(`Show ${cube.toLocaleString("en")} object`), await wayOf(drawn.id));
    await w3.locator(".to-cube").click();
    await w3.waitForSelector(".wg-coverage", { state: "attached" });
    const said = await w3.locator(".wg-stage").innerText();
    ok("cube draws as many as announced", said.includes(`${cube.toLocaleString("en")} of ${count.toLocaleString("en")}`), said.slice(0, 300));
    await w3.goBack();
    await w3.waitForSelector("[data-ready]");
    ok("back returns to the house", (await w3.locator("#house").inputValue()) === drawn.id, w3.url());
  } else console.log("skip  this build draws no house that names place and time");
  await w3.getByRole("link", { name: "Home" }).click();
  await w3.getByRole("link", { name: "Compare institutions" }).click();
  await w3.waitForSelector("[data-ready]");
  ok("home leads to the view", w3.url().includes("view=institutions"), w3.url());

  const phone = await open({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true });
  for (const q of ["", "&ask=when&check=form&house=wien-museum", "&ask=who&check=meaning", "&ask=where-when&house=graz-museum"]) {
    await phone.goto(`${U}&lang=de${q}`);
    await phone.waitForSelector("[data-ready]");
    const width = await phone.evaluate(() => { const pane = document.querySelector(".workspace-main"); return [Math.max(pane.scrollWidth, document.querySelector(".houses").getBoundingClientRect().right), innerWidth]; });
    ok(`phone fits ${q || "start"}`, width[0] <= width[1], width);
    const drawn = await phone.locator("#figure").evaluate((e) => { const { width: w, height: t } = e.getBoundingClientRect(); return [w, t]; });
    ok(`phone draws the figure ${q || "start"}`, drawn[0] > 300 && drawn[1] > 100, drawn);
  }
  await phone.goto(`${U}&lang=de`);
  await phone.waitForSelector("[data-ready]");
  await phone.locator('.lines [data-key="who"]').tap();
  ok("phone shows the result of a tapped line", await phone.locator("#question").evaluate((e) => e.getBoundingClientRect().bottom < innerHeight), "");
  await b.close();
  console.log(failed ? `${failed} failed` : "all passed");
  process.exit(failed ? 1 : 0);
})();
