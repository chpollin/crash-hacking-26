"""Install the local version switcher without altering the archived pilot."""

import shutil
from collections.abc import Callable
from pathlib import Path

FIRST = "0b3e7f4fd192584be7100164495897470469877e"

NAV = """
<nav id="versions" lang="en" aria-label="Experiment versions">
  <a href="/#development">Development</a>
  <select aria-label="Version">
    <option value="/">Main edition</option>
    <option value="/first/">1 German cube</option>
    <option value="/early/">2 Early cube</option>
    <option value="/published/">3 Published pilot</option>
    <option value="/collections/">4 Collections</option>
    <option value="/collections/?view=ledger">5 Provenance</option>
    <option value="/basel/">Basel experiment</option>
  </select>
  <button type="button">Open</button>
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
  align-items: center;
  justify-content: flex-end;
  gap: .5rem;
  padding: .2rem clamp(.35rem, 2vw, 2rem);
  min-inline-size: 0;
  background: #f3f5f7;
  color: #242d35;
  font: 500 .875rem/1.35 Inter, system-ui, sans-serif;
}
#versions a { color: #82304b; margin-inline-end: auto; text-underline-offset: .2em; }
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
const cubes = ["/", "/first/", "/early/", "/published/"];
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

// Keep only the geographic selection understood by all three pilot interfaces.
function destination(target) {
  if (target === "/collections/") return target + "?view=collections";
  if (target === "/offline/") return target + "?view=map";
  if (!cubes.includes(target)) return target;
  const pilots = ["/", "/published/"];
  if (pilots.includes(path) && pilots.includes(target) && location.search) {
    return target + location.search + location.hash;
  }
  if (target === "/" && !cubes.includes(path)) return "/";
  const q = new URLSearchParams(cubes.includes(path) ? location.search : "");
  const german = target === "/first/";
  const map = q.get("view") === "map" || q.get("ansicht") === "karte";
  const result = new URLSearchParams();
  if (german) result.set("ansicht", map ? "karte" : "wuerfel");
  else result.set("view", map ? "map" : "cube");
  const aliases = {
    origin:"herkunft", role:"rolle", provider:"bestand", specimens:"naturkunde",
    from:"von", to:"bis", place:"ort", open:"offen", bin:"bin", year:"jahr",
    record:"rec", window:"fenster"
  };
  for (const [en, de] of Object.entries(aliases)) {
    const value = q.get(en) ?? q.get(de);
    if (value) result.set(german ? de : en, value);
  }
  return target + "?" + result;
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
    folders = ["", "first", "early", "published", "collections", "basel"]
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
