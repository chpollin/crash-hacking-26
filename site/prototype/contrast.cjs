// WCAG contrast of every colour token of the three variants against its grounds, and of the
// origin colours against each other. Writes data/site/design/contrast.md.
//   node site/prototype/contrast.cjs
const fs = require("fs");
const path = require("path");

const VARIANTS = { a: "A Würfel mit Zeitwand", b: "B Karte und Zeitband", c: "C Belegt oder vorgeschlagen" };
const lum = (hex) => {
  const v = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
};
const ratio = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};
const tokens = (file) => {
  const css = fs.readFileSync(file, "utf8");
  const root = css.match(/:root\s*\{([^}]*)\}/)[1];
  return Object.fromEntries([...root.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1], m[2].toLowerCase()]));
};

const out = ["# Contrast of the design variants", "", "Computed by `site/prototype/contrast.cjs` from the `:root` tokens of `site/prototype/{a,b,c}.css` (WCAG 2 relative luminance). Requirement: text equivalents (`--t-*`, drawn as text bars) 4.5:1, graphic marks (`--m-*`) 3:1 against every ground they sit on. Surfaces and hairlines (`--f-*`) carry no information on their own and have no requirement; where a light fill does carry information, the row names the outline that gives it the 3:1 edge.", ""];
let failures = 0;
for (const [k, name] of Object.entries(VARIANTS)) {
  const t = tokens(path.join(__dirname, `${k}.css`));
  const grounds = Object.entries(t).filter(([n]) => n.startsWith("g-"));
  const surfaces = Object.entries(t).filter(([n]) => ["f-floor", "f-rim", "f-wall"].includes(n));
  out.push(`## ${name}`, "", `| Token | Colour | Role | ${[...grounds, ...surfaces].map(([n]) => `vs ${n} ${t[n]}`).join(" | ")} | Result |`, `|---|---|---|${[...grounds, ...surfaces].map(() => "---|").join("")}---|`);
  for (const [n, v] of Object.entries(t)) {
    if (n.startsWith("g-")) continue;
    const role = n.startsWith("t-") ? "text" : n.startsWith("m-") ? "mark" : "surface";
    const need = role === "text" ? 4.5 : role === "mark" ? 3 : 0;
    // text bars sit on page and panel grounds; marks also on the floor, rim and wall surfaces
    const against = role === "text" ? grounds : [...grounds, ...surfaces];
    const cells = [...grounds, ...surfaces].map(([gn, gv]) => (against.some(([an]) => an === gn) ? ratio(v, gv).toFixed(2) : "–"));
    const min = Math.min(...against.map(([, gv]) => ratio(v, gv)));
    let result = need ? (min >= need ? `pass (min ${min.toFixed(2)})` : `FAIL (min ${min.toFixed(2)} < ${need})`) : "no requirement";
    if (need && min < need) failures++;
    out.push(`| --${n} | ${v} | ${role} | ${cells.join(" | ")} | ${result} |`);
  }
  out.push("");
  const o = ["m-inst", "m-auth", "m-llm"];
  out.push("Origin colours against each other (colour is never the only cue; second cue named in the brief):", "", "| Pair | Ratio |", "|---|---|");
  for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) out.push(`| --${o[i]} ${t[o[i]]} / --${o[j]} ${t[o[j]]} | ${ratio(t[o[i]], t[o[j]]).toFixed(2)} |`);
  out.push(`| inverse text bar --g-page on --t-ink | ${ratio(t["g-page"], t["t-ink"]).toFixed(2)} |`, "");
}
out.push("## Notes", "",
  "- `--f-noplace` (B, light fill of the bars below the baseline) and `--f-part3` (C, ground of the hatched \"weder noch\" segment) are light on purpose; their information edge is the outline `--m-noplace-line` and `--m-part3-line`, both listed above as marks.",
  "- `--f-heat-min` (B) is the light end of the sequential heat ramp; low cells fall below 3:1 against white by design of a sequential ramp, so the matrix leaves zero cells empty and a cell's existence (not its tone) shows that records exist.",
  "- `--f-llm-ground` (B) is the ground of the amber hatch; the hatch lines and the wedge outline use `--m-llm`.",
  "- Hairlines (`--f-hairline`, `--f-grid`) separate surfaces and carry no data.",
  "", `Failures among text and mark tokens: ${failures}.`);
const file = path.resolve(__dirname, "../../data/site/design/contrast.md");
fs.writeFileSync(file, out.join("\n") + "\n");
console.log(`wrote ${file}; failures ${failures}`);
