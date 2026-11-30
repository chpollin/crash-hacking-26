"""Cut the vendored Europe base map site/assets/basemap.json from Natural Earth 1:50m shapefiles.

    python -X utf8 site/make_basemap.py <folder with the unpacked Natural Earth zips>

Expects the unpacked folders ne_50m_coastline/, ne_50m_rivers_lake_centerlines/ and
ne_50m_admin_0_boundary_lines_land/ (naciscdn.org/naturalearth/50m/, public domain; downloaded
with the human operator's consent, 2026-11-30, and kept outside the repository). Reads the
polyline shapes with the standard library, clips them to the Europe window (decision Europe map,
plan.md), drops points closer than SIMPLIFY degrees to the previous kept point and rounds to two
decimals, so the page loads a small file. Output: {"source", "coast", "rivers", "borders"}, each a
list of lines of [lon, lat].
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "site" / "assets" / "basemap.json"
# Europe with Iceland, the north of Scandinavia, the Urals and the Mediterranean rim.
WINDOW = (-25.0, 34.0, 60.0, 72.0)  # lon0, lat0, lon1, lat1
SIMPLIFY = 0.04
LAYERS = {
    "coast": "ne_50m_coastline",
    "rivers": "ne_50m_rivers_lake_centerlines",
    "borders": "ne_50m_admin_0_boundary_lines_land",
}
SOURCE = (
    "Natural Earth, 1:50m coastline, rivers and lake centerlines, admin 0 land boundaries, "
    "public domain, https://www.naturalearthdata.com"
)


def polylines(shp: Path) -> list[list[tuple[float, float]]]:
    """Every part of every PolyLine (type 3) or Polygon (type 5) record of a shapefile."""
    data = shp.read_bytes()
    lines = []
    pos = 100  # the main file header is 100 bytes
    while pos + 8 <= len(data):
        _, length = struct.unpack(">ii", data[pos : pos + 8])
        rec = data[pos + 8 : pos + 8 + 2 * length]
        pos += 8 + 2 * length
        (kind,) = struct.unpack("<i", rec[:4])
        if kind not in (3, 5):
            continue
        n_parts, n_points = struct.unpack("<ii", rec[36:44])
        parts = list(struct.unpack(f"<{n_parts}i", rec[44 : 44 + 4 * n_parts]))
        start = 44 + 4 * n_parts
        pts = [
            struct.unpack("<dd", rec[start + 16 * i : start + 16 * i + 16])
            for i in range(n_points)
        ]
        for i, p0 in enumerate(parts):
            p1 = parts[i + 1] if i + 1 < n_parts else n_points
            lines.append(pts[p0:p1])
    return lines


def inside(p: tuple[float, float]) -> bool:
    lon0, lat0, lon1, lat1 = WINDOW
    return lon0 <= p[0] <= lon1 and lat0 <= p[1] <= lat1


def clip_and_thin(line: list[tuple[float, float]]) -> list[list[list[float]]]:
    """Runs of the line inside the window, thinned; a run needs two points."""
    out, run, last = [], [], None
    for p in line:
        if not inside(p):
            if len(run) > 1:
                out.append(run)
            run, last = [], None
            continue
        if last is None or abs(p[0] - last[0]) + abs(p[1] - last[1]) >= SIMPLIFY:
            run.append([round(p[0], 2), round(p[1], 2)])
            last = p
    if len(run) > 1:
        out.append(run)
    return out


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    result = {"source": SOURCE}
    for key, name in LAYERS.items():
        shp = src / name / f"{name}.shp"
        if not shp.is_file():
            sys.exit(f"missing {shp}")
        result[key] = [run for line in polylines(shp) for run in clip_and_thin(line)]
    OUT.write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    sizes = {k: len(v) for k, v in result.items() if k != "source"}
    print(f"wrote {OUT.relative_to(REPO)}: {sizes}, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
