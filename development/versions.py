"""Install the local version switcher without altering the archived pilot."""

import shutil
from collections.abc import Callable
from pathlib import Path

FIRST = "0b3e7f4fd192584be7100164495897470469877e"

NAV = """
<nav id="versions" lang="en" aria-label="Experiment versions">
  <a href="/#development">Development</a>
  <a id="version-defaults" hidden>Defaults</a>
  <select aria-label="Version">
    <option value="/">Main edition</option>
    <option value="/first/">1 German cube</option>
    <option value="/early/">2 Early cube</option>
    <option value="/published/">3 Published pilot</option>
    <option value="/combined/">Previous combined cube</option>
    <option value="/collections/">4 Collections</option>
    <option value="/collections/?view=ledger">5 Provenance</option>
    <option value="/basel/">Basel experiment</option>
  </select>
  <button type="button">Open</button>
  <span id="version-note" hidden></span>
</nav>
<script type="module" src="/versions.js"></script>
"""

STYLE = """
body:has(> #versions) { grid-template-rows: auto auto minmax(0, 1fr); }
body:has(> #versions) > #workspace { grid-row: 2 / -1; }
body.is-start:has(.experiment-nav) #versions { display: none; }
#versions {
  position: sticky;
  inset-block-start: 0;
  z-index: 4;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: .5rem;
  padding: .2rem clamp(.35rem, 2vw, 2rem);
  min-inline-size: 0;
  background: #f3f5f7;
  color: #242d35;
  font: 500 .875rem/1.35 Inter, system-ui, sans-serif;
}
#versions a { color: #82304b; text-underline-offset: .2em; }
#versions a:first-child { margin-inline-end: auto; }
#versions select { max-inline-size: min(14rem, 38vw); }
#version-note { flex-basis: 100%; text-align: end; }
@media (max-width: 27rem) {
  #versions { gap: .35rem; font-size: .8125rem; }
  #versions select { max-inline-size: calc(100vw - 14rem); }
}
#versions :is(select,button) {
  font: inherit;
  color: inherit;
  background: white;
  padding: .25rem;
  border: 1px solid #79818a;
  border-radius: .2rem;
  min-inline-size: 0;
  min-block-size: 2rem;
  cursor: pointer;
}
#versions button { color: #82304b; flex: none; padding-inline: .5rem; }
#versions :focus-visible { outline: 2px solid #82304b; outline-offset: 1px; }
"""

SCRIPT = """
const nav = document.getElementById("versions");
const select = nav.querySelector("select");
const path = location.pathname.replace(/index[.]html$/, "");
const ledger = "/collections/?view=ledger";
const pilots = ["/", "/published/", "/combined/"];
const cubes = [...pilots, "/first/", "/early/"];
const defaults = document.getElementById("version-defaults");
if (cubes.includes(path)) {
  defaults.hidden = false;
  defaults.href = path + (path === "/first/" ? "?ansicht=wuerfel" : "?view=cube");
  defaults.title = "Open this cube with its original settings";
}
const title = document.title;
let pending = false;
select.addEventListener("input", () => { pending = true; });
function sync() {
  if (pending) return;
  const view = new URLSearchParams(location.search).get("view");
  select.value = path === "/collections/" && view === "ledger" ? ledger : path;
  const label = select.selectedOptions[0].textContent;
  document.title = label === title ? title : label + " | " + title;
}
sync();
window.addEventListener("pageshow", event => {
  if (event.persisted) {
    pending = false;
    sync();
  }
});
if (path === "/collections/") {
  const workspace = document.getElementById("workspace");
  new MutationObserver(sync).observe(workspace, {
    attributes: true, attributeFilter: ["aria-current"], subtree: true
  });
}

const differences = {
  years: "This cube always includes years before 1400.",
  filters: "Some filters are unavailable here. The selection may include additional records.",
  view: "This edition opens the cube instead of the selected view.",
  decade: "This edition opens the place across decades.",
  collection: "This edition opens its own dataset without the previous selection."
};
const note = document.getElementById("version-note");
if (location.hash.startsWith("#changed=")) {
  note.textContent = location.hash.slice(9).split(",")
    .filter(key => Object.hasOwn(differences, key)).map(key => differences[key]).join(" ");
  note.hidden = !note.textContent;
}

function home(edition) {
  return ["/combined/", "/published/"].includes(edition) ? "-25,34,60,72" : "5,45,20,55.5";
}

function destination(target) {
  if (!cubes.includes(target)) {
    const url = target === "/collections/" ? target + "?view=collections" :
      target === "/offline/" ? target + "?view=map" : target;
    return url + (cubes.includes(path) ? "#changed=collection" : "");
  }
  const cube = target + (target === "/first/" ? "?ansicht=wuerfel" : "?view=cube");
  if (!cubes.includes(path)) return cube + "#changed=collection";
  if (!location.search) return cube;
  const q = new URLSearchParams(location.search);
  const changes = [];
  const aliases = {
    view:"ansicht", part:"teil", origin:"herkunft", role:"rolle", provider:"bestand",
    specimens:"naturkunde", from:"von", to:"bis", place:"ort", open:"offen",
    bin:"bin", year:"jahr", record:"rec", window:"fenster"
  };
  for (const [en, de] of Object.entries(aliases)) {
    if (en === de || !q.has(de)) continue;
    if (!q.has(en)) q.set(en, q.get(de));
    q.delete(de);
  }
  const views = {karte:"map", wuerfel:"cube", liste:"list", "ohne-ort":"without-place"};
  const parts = {karte:"map", datum:"date-only", ort:"place-only", weder:"neither"};
  for (const [key, labels] of [["view", views], ["part", parts]]) {
    if (Object.hasOwn(labels, q.get(key))) q.set(key, labels[q.get(key)]);
  }
  if (!q.has("window") && home(path) !== home(target)) q.set("window", home(path));
  const full = path === "/" ? q.get("early") !== "0" :
    !pilots.includes(path) || q.get("early") === "1";
  q.delete("early");
  if (pilots.includes(target)) {
    if (full !== (target === "/")) q.set("early", full ? "1" : "0");
  } else if (!full) changes.push("years");
  if (target === path) return location.href;
  const query = params => params.toString().replaceAll("%2C", ",");
  if (pilots.includes(path) && pilots.includes(target)) {
    return target + "?" + query(q) + (location.hash.startsWith("#changed=") ? "" : location.hash);
  }
  const german = target === "/first/";
  const result = new URLSearchParams();
  if (!q.has("view")) q.set("view", "map");
  if (target === "/early/" && q.get("view") === "explore" &&
      ["date-only", "neither", "without-place"].includes(q.get("part"))) {
    q.set("view", "without-place");
    if (q.get("part") === "without-place") q.delete("part");
  }
  for (const [key, value] of q) {
    if (key === "early") result.set(key, value);
    else if (!Object.hasOwn(aliases, key)) {
      changes.push(key === "decade" ? "decade" : "filters");
    } else if (key === "view" || key === "part") {
      const labels = key === "view" ? views : parts;
      const id = Object.keys(labels).find(id => labels[id] === value);
      if (key === "view" && (!id || (pilots.includes(target) && value === "list") ||
          (german && value === "without-place"))) {
        changes.push("view");
        result.set(german ? "ansicht" : "view", german ? "wuerfel" : "cube");
      } else if (!id) changes.push("filters");
      else result.set(german ? aliases[key] : key, german ? id : value);
    } else result.set(german ? aliases[key] : key, value);
  }
  const notice = changes.length ? "#changed=" + [...new Set(changes)].join(",") : "";
  return target + "?" + query(result) + notice;
}
nav.querySelector("button").addEventListener("click", () => {
  location.assign(destination(select.value));
});
"""


def install(out: Path, archive: Callable[..., None]) -> None:
    """Add navigation to generated pages only, after building the landing page."""
    first = out / "first"
    if not (first / "main.js").exists():
        archive(
            FIRST + ":site",
            first,
            "index.html",
            "main.js",
            "assets",
            "fonts",
            "geo",
            "shared",
        )
    for path in (first / "geo/cube.js", first / "shared/panel.js"):
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace(" \u00b7 ", ", "), encoding="utf-8")
    if not (first / "data/bins.json").exists():
        shutil.copytree(out / "pilot/data", first / "data", dirs_exist_ok=True)
    if not (out / "published/main.js").exists():
        shutil.copytree(out / "pilot", out / "published", dirs_exist_ok=True)
    (out / "versions.js").write_text(SCRIPT, encoding="utf-8")
    (out / "versions.css").write_text(STYLE, encoding="utf-8")
    folders = ["", "first", "early", "published", "combined", "collections", "basel"]
    nav = NAV
    if (out / "offline/index.html").exists():
        folders.append("offline")
        nav = nav.replace(
            "</select>", '<option value="/offline/">December subset</option></select>'
        )
    for folder in folders:
        page = out / folder / "index.html"
        html = page.read_text(encoding="utf-8")
        if folder == "basel":
            # The version menu adds a button before the standalone example.
            html = html.replace(
                "document.querySelector('button')",
                "document.querySelector('header button')",
            )
        if 'id="versions"' in html:
            start = html.index('<nav id="versions"')
            end = html.index("</nav>", start) + len("</nav>")
            page.write_text(
                html[:start] + nav.strip().split("\n<script")[0] + html[end:],
                encoding="utf-8",
            )
            continue
        css = '<link rel="stylesheet" href="/versions.css">'
        if folder == "basel":
            html = html.replace("<main>", css + nav + "<main>", 1)
        else:
            html = html.replace("</head>", css + "</head>", 1)
            html = html.replace("<body>", "<body>" + nav, 1)
        if 'id="versions"' not in html:
            raise ValueError(f"Missing navigation target in {page}")
        page.write_text(html, encoding="utf-8")
