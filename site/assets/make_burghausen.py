"""Build local map sheets from OpenFreeMap's November 22, 2026 vector tiles.

Install mapbox-vector-tile==2.2.0 and shapely==2.1.2 in a build environment.
Download the selected area's tiles into a temporary directory, then run
python site/assets/make_burghausen.py <temporary directory> [area].
The default area is burghausen. Use one pair of ranges in the URL for each area.
After building the sheets, pass regional-places as the area to derive the
settlement labels for the wider view from the bundled sheets.

curl --fail --compressed -A "Found-in-Space-and-Time (chpollin/crash-hacking-26)" \
    "https://tiles.openfreemap.org/planet/20261122_124456_pt/10/[546-550]/[354-356].pbf" -o "#1-#2.pbf"

Burghausen: x 546-550, y 354-356
Melk: x 554-556, y 354-356
Wien: x 558-559, y 354-355
Berlin: x 549-550, y 335-336
Hamburg: x 539-540, y 330-331

Source: OpenFreeMap, © OpenMapTiles, © OpenStreetMap contributors.
The extracted database is distributed under ODbL 1.0:
https://opendatacommons.org/licenses/odbl/1-0/ and https://www.openstreetmap.org/copyright
Schema: https://openmaptiles.org/schema/. Coordinates are local XYZ tile pixels
at zoom 10, extent 4096, in Web Mercator with positive y pointing south.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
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
REGIONAL_PLACE_RANK = {**PLACE_RANK, "suburb": 2, "quarter": 3, "neighbourhood": 3}
AREAS = {
    "burghausen": (range(546, 551), range(354, 357)),
    "melk": (range(554, 557), range(354, 357)),
    "wien": (range(558, 560), range(354, 356)),
    "berlin": (range(549, 551), range(335, 337)),
    "hamburg": (range(539, 541), range(330, 332)),
}
REGIONAL_PLACES = "regional-places"


def points(coordinates: Iterable[tuple[float, float]]) -> list[list[int]]:
    return [[round(x), round(y)] for x, y in coordinates]


def extract(source: Path, area: str) -> dict:
    columns, rows = AREAS[area]
    ranks = PLACE_RANK if area == "burghausen" else REGIONAL_PLACE_RANK
    tiles = []
    labels = []
    for x in columns:
        for y in rows:
            raw = (source / f"{x}-{y}.pbf").read_bytes()
            data = decode(raw, default_options={"y_coord_down": True})
            tile = {"x": x, "y": y}
            for key, (layer, classes) in LAYERS.items():
                paths = []
                for feature in data.get(layer, {}).get("features", []):
                    props = feature["properties"]
                    if props.get("class") not in classes:
                        continue
                    geometry = (
                        shape(feature["geometry"]).intersection(FRAME).simplify(2)
                    )
                    for part in getattr(geometry, "geoms", [geometry]):
                        if part.is_empty:
                            continue
                        if part.geom_type == "Polygon" and part.area > 60:
                            paths.append(
                                [
                                    points(ring.coords)
                                    for ring in [part.exterior, *part.interiors]
                                ]
                            )
                        elif part.geom_type == "LineString" and key in (
                            "stream",
                            "road",
                        ):
                            paths.append(points(part.coords))
                            name = props.get("name")
                            if key == "stream" and name and part.length > 150:
                                # Provide repeated real positions along long waterways so a
                                # zoom window can name its visible reach even near a tile edge.
                                for i in range(0, int(part.length), 140):
                                    at = part.interpolate(min(i + 70, part.length))
                                    labels.append(
                                        [x, y, round(at.x), round(at.y), name, -1]
                                    )
                tile[key] = paths
            for feature in data.get("place", {}).get("features", []):
                props = feature["properties"]
                place = props.get("class")
                name = props.get("name")
                u, v = feature["geometry"]["coordinates"]
                if place in ranks and name and 0 <= u < EXTENT and 0 <= v < EXTENT:
                    labels.append([x, y, u, v, name, ranks[place]])
            tiles.append(tile)
    return {"zoom": 10, "extent": EXTENT, "tiles": tiles, "labels": labels}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "area", nargs="?", choices=[*AREAS, REGIONAL_PLACES], default="burghausen"
    )
    args = parser.parse_args()
    target = Path(__file__).with_name(f"{args.area}.json")
    if args.area == REGIONAL_PLACES:
        labels = []
        for area in AREAS:
            atlas = json.loads(
                target.with_name(f"{area}.json").read_text(encoding="utf-8")
            )
            for x, y, u, v, name, rank in atlas["labels"]:
                if rank in (0, 1):
                    priority = -1 if name.casefold() == area else rank
                    labels.append([x, y, u, v, name, priority])
        export = {"zoom": atlas["zoom"], "extent": atlas["extent"], "labels": labels}
    else:
        export = extract(args.source, args.area)
    target.write_text(
        json.dumps(export, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
