"""Build burghausen.json from OpenFreeMap's November 22, 2026 vector tiles.

Install mapbox-vector-tile==2.2.0 and shapely==2.2.0 in a build environment.
Download the fifteen tiles into a temporary directory with curl, then run
python site/assets/make_burghausen.py <temporary directory>.

curl --fail --compressed "https://tiles.openfreemap.org/planet/20261122_124456_pt/10/[546-550]/[354-356].pbf" -o "#1-#2.pbf"

Source: OpenFreeMap, © OpenMapTiles, © OpenStreetMap contributors.
The extracted database is distributed under ODbL 1.0:
https://opendatacommons.org/licenses/odbl/1-0/ and https://www.openstreetmap.org/copyright
Schema: https://openmaptiles.org/schema/. Coordinates are local XYZ tile pixels
at zoom 10, extent 4096, in Web Mercator with positive y pointing south.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from mapbox_vector_tile import decode
from shapely.geometry import box, shape

EXTENT = 4096
FRAME = box(0, 0, EXTENT, EXTENT)
LAYERS = {
    "wood": ("landcover", {"wood"}),
    "built": ("landuse", {"residential", "industrial", "commercial", "retail"}),
    "water": ("water", {"river", "lake"}),
    "stream": ("waterway", {"river"}),
    "road": ("transportation", {"trunk", "primary", "secondary", "motorway"}),
}
PLACE_RANK = {"city": 0, "town": 1, "village": 2}


def points(coordinates):
    return [[round(x), round(y)] for x, y in coordinates]


def extract(source: Path) -> dict:
    tiles = []
    labels = []
    for x in range(546, 551):
        for y in range(354, 357):
            raw = (source / f"{x}-{y}.pbf").read_bytes()
            data = decode(raw, default_options={"y_coord_down": True})
            tile = {"x": x, "y": y}
            for key, (layer, classes) in LAYERS.items():
                paths = []
                for feature in data.get(layer, {}).get("features", []):
                    props = feature["properties"]
                    if props.get("class") not in classes:
                        continue
                    geometry = shape(feature["geometry"]).intersection(FRAME).simplify(2)
                    for part in getattr(geometry, "geoms", [geometry]):
                        if part.is_empty:
                            continue
                        if part.geom_type == "Polygon" and part.area > 60:
                            paths.append([points(ring.coords) for ring in [part.exterior, *part.interiors]])
                        elif part.geom_type == "LineString" and key in ("stream", "road"):
                            paths.append(points(part.coords))
                            name = props.get("name")
                            if key == "stream" and name and part.length > 150:
                                # Provide repeated real positions along long waterways so a
                                # zoom window can name its visible reach even near a tile edge.
                                for i in range(0, int(part.length), 140):
                                    at = part.interpolate(min(i + 70, part.length))
                                    labels.append([x, y, round(at.x), round(at.y), name, -1])
                tile[key] = paths
            for feature in data.get("place", {}).get("features", []):
                props = feature["properties"]
                place = props.get("class")
                name = props.get("name")
                u, v = feature["geometry"]["coordinates"]
                if place in PLACE_RANK and name and 0 <= u < EXTENT and 0 <= v < EXTENT:
                    labels.append([x, y, u, v, name, PLACE_RANK[place]])
            tiles.append(tile)
    return {"zoom": 10, "extent": EXTENT, "tiles": tiles, "labels": labels}


if __name__ == "__main__":
    atlas = extract(Path(sys.argv[1]))
    target = Path(__file__).with_name("burghausen.json")
    target.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
