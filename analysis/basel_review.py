"""Generate an isolated, local two-record review page outside the reader study."""

import argparse
import shutil
from html import escape
from pathlib import Path

from analysis.evidence_study import assemble, require

STYLE = """
@font-face{font-family:Inter;src:url(inter-latin.woff2)}
*{box-sizing:border-box}
body{margin:0;background:#faf9f6;color:#172840;font:16px/1.45 Inter,Arial,sans-serif}
main{width:min(980px,92%);margin:7vh auto}
header,footer,.pair,.line,summary{display:flex;align-items:center;justify-content:space-between}
header{border-top:3px solid #89234a;padding-top:16px}
strong{color:#89234a;letter-spacing:.13em}
h1,h2{font:normal 46px/1.1 Georgia,serif;margin:24px 0}
.pair{align-items:stretch;gap:24px}
article{flex:1;min-width:0;background:white;border:1px solid #ddd9d2;padding:24px;border-radius:12px}
h2{font-size:26px;margin:12px 0 24px;min-height:3.3em;text-wrap:balance}
small,footer,summary{font-size:14px;color:#526174}
.line{gap:8px;flex-wrap:wrap}
.line b{font-weight:600;font-size:15px}
.link{padding:14px;margin:16px 0 0;background:#f8edf1;border-left:3px solid #91244b;color:#7a1d3d}
.field{background:#e9f1f8;border-color:#386084;color:#244764}
.link b{display:block}
.link span{font-size:14px}
summary{cursor:pointer;min-height:46px;color:#802044}
summary::after{content:"+";font-size:21px}
details[open] summary::after{content:"-"}
p{font-size:14px;margin:0 0 12px;overflow-wrap:anywhere}
footer{margin-top:14px;flex-wrap:wrap;gap:6px}
a{color:#802044;text-underline-offset:3px}
@media(max-width:740px){
main{margin:12px auto}
header{padding-top:8px}
h1{font-size:31px;margin:12px 0}
h2{font-size:21px;min-height:0;margin:6px 0 12px}
.pair{display:grid;grid-template-columns:100%;gap:10px}
article{padding:12px 14px 0}
.link{margin-top:8px;padding:8px 10px}
small,footer,summary{font-size:13px}
}
"""


def card(case, label, expected):
    (place,) = [p for p in case["places"] if p["label"] == "Basel"]
    require(
        place["uri"] == "https://sws.geonames.org/2661604/"
        and place["node"] == "kp:place/label-basel"
        and place["status"] == "disputed"
        and place["field"] == "spatial"
        and (place["inField"], place["role"]) == expected
        and case["rights"] == "http://creativecommons.org/publicdomain/zero/1.0/"
        and case["portal"] == "https://kulturpool.at/objekte/" + case["id"],
        case["id"],
    )
    supplied = place["inField"]
    origin = "ID in catalogue field" if supplied else "ID only in shared graph entry"
    role = "Role unspecified" if supplied else "Place of manufacture"
    wording = " / ".join(map(escape, case["fields"]["spatial"]))
    return f"""
    <article lang="en">
    <small>{label} / {case["time"]["start"]}</small>
    <h2 lang="de">{escape(case["title"])}</h2>
    <div class="line"><small>Catalogue</small><b>Basel — {role}</b></div>
    <div class="link {"field" if supplied else ""}">
    <b>{origin}</b><span>GeoNames 2661604 — match disputed</span></div>
    <details><summary>Check source</summary>
    <p>Catalogue / spatial<br>{wording}</p>
    <p>Shared entry / {escape(place["node"])}<br>{escape(place["uri"])}</p>
    <p>CRASH disputes the ID match. The export gives no reason and does not identify who first linked the shared entry.</p>
    <p><a href="{escape(case["portal"])}">Kulturpool record</a></p>
    </details></article>"""


def build(out):
    cases = assemble()
    left = card(cases["print"], "Print", (False, "creation"))
    right = card(cases["concert"], "Concert", (True, "unknown"))
    out.mkdir(parents=True, exist_ok=False)
    for name in ("inter-latin.woff2", "OFL-Inter.txt"):
        shutil.copyfile(Path("site/fonts") / name, out / name)
    (out / "index.html").write_text(
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Basel / CRASH</title><style>{STYLE}</style>
        <main><header><strong>CRASH</strong><small>Place comparison</small></header>
        <h1>Basel in two records</h1><div class="pair">{left}{right}</div>
        <footer>Kulturpool / CC0 metadata</footer></main></html>""",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
