"""The site's counting model against the real export, through the Node golden harness.

Runs tests/site/golden.mjs (skipped without node or without site/data) and checks, for every
state of the harness: the total is the sum of the four composition parts; the facet counts
reconcile with the total; the composition and every exact origin and role facet equal a
recount from bins.json and the bin files written here independently of the JavaScript model;
and a cold value that differs from its loaded value is flagged as an estimate.
"""

import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import parse_qs

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "site" / "data"
HARNESS = Path(__file__).with_name("golden.mjs")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")

ROLE_PRED = {
    "depicted": "depictedPlace",
    "creation": "creationPlace",
    "current": "currentPlace",
    "unassigned": "place",
    "publication": "publicationPlace",
}
ROLE_CODE = {"depicted": "d", "creation": "e", "current": "a", "unassigned": "o"}
ROLE_CODE["publication"] = "p"
ORIGIN_CODE = {
    "institution": "i",
    "authority": "a",
    "llm-agent": "l",
    "rule-link": "t",
    "rule-text": "x",
}
ORIGIN_OFF = {"llm-agent", "rule-text"}
NATURKUNDE = "ooe-landes-kultur-gmbh"


@pytest.fixture(scope="module")
def golden(tmp_path_factory) -> dict:
    if not (DATA / "bins.json").exists():
        pytest.skip("needs site/data built from the export")
    out = tmp_path_factory.mktemp("golden") / "golden.json"
    subprocess.run(["node", str(HARNESS), str(out)], check=True, timeout=300)
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def export() -> dict:
    data = json.loads((DATA / "bins.json").read_text(encoding="utf-8"))
    recs = []
    for b in data["bins"]:
        if b["place"] not in data["places"]:
            continue
        path = DATA / "bins" / f"{b['id']}.json"
        for r in json.loads(path.read_text(encoding="utf-8"))["records"]:
            recs.append((b["place"], r))
    data["_records"] = recs
    return data


def _states() -> dict:
    """The harness's states, read from its source so both sides use the same list."""
    text = HARNESS.read_text(encoding="utf-8")
    body = text[
        text.index("export const STATES = {") : text.index(
            "};", text.index("export const STATES")
        )
    ]
    graz = text.split('export const GRAZ = "')[1].split('"')[0]
    states = {}
    for line in body.splitlines()[1:]:
        name, _, q = line.strip().partition(":")
        if not q:
            continue
        q = q.strip().rstrip(",").strip('"`').replace("${GRAZ}", graz)
        states[name.strip()] = q
    return states


def _selection(query: str, meta: dict) -> dict:
    q = {k: v[0] for k, v in parse_qs(query).items()}
    order = [{"rule": "rule-text"}.get(o, o) for o in meta["originOrder"]]
    roles = meta["roleOrder"]
    if "origin" in q:
        codes = set(q["origin"].split(","))
        origins = {o for o in order if ORIGIN_CODE.get(o) in codes}
    else:
        origins = {o for o in order if o not in ORIGIN_OFF}
    role_default = {r for r in roles if r != "publication"}
    picked = {r for r in roles if ROLE_CODE.get(r) in set(q.get("role", "").split(","))}
    role_on = picked or role_default
    narrows = any(
        o not in origins for o in order if o not in ORIGIN_OFF and o != "institution"
    ) or bool(role_default - role_on)
    return {
        "order": order,
        "roles": roles,
        "origins": origins,
        "role_on": role_on,
        "from": int(q["from"]) if "from" in q else None,
        "to": int(q["to"]) if "to" in q else None,
        "providers": set(q["provider"].split(",")) if "provider" in q else None,
        "hidden": set() if q.get("specimens") == "1" else {NATURKUNDE},
        "place": q.get("place"),
        "placed_only": "place" in q or narrows,
    }


def _tests(data: dict, s: dict):
    """The filter tests of a selection: place, provider, time and the role of a predicate."""
    places = data["places"]

    def in_place(key: str) -> bool:
        return (
            not s["place"]
            or key == s["place"]
            or s["place"] in places[key].get("within", [])
        )

    def prov_ok(slug: str) -> bool:
        return slug not in s["hidden"] and (
            s["providers"] is None or slug in s["providers"]
        )

    def time_ok(y) -> bool:
        return (s["from"] is None or y >= s["from"]) and (
            s["to"] is None or y <= s["to"]
        )

    def role_of(pred: str) -> str:
        local = str(pred or "").rsplit(":", 1)[-1].rsplit("/", 1)[-1].rsplit("#", 1)[-1]
        return next((r for r in s["roles"] if ROLE_PRED.get(r) == local), "unassigned")

    return in_place, prov_ok, time_ok, role_of


def _placed(data: dict, s: dict):
    """Placed records and place-only cells as (dated, origin, role, n, passes place, time and
    provider)."""
    in_place, prov_ok, time_ok, role_of = _tests(data, s)
    for place, r in data["_records"]:
        pl = r.get("placement") or {}
        origin = {"rule": "rule-text"}.get(pl.get("originKey"), pl.get("originKey"))
        ok = (
            in_place(place)
            and time_ok(r["y"])
            and prov_ok(str(r["provider"]).rsplit("/", 1)[-1])
        )
        yield True, origin, role_of(pl.get("predicate")), 1, ok
    # Place-only records have no year and are absent once a time range is set.
    if s["from"] is None and s["to"] is None:
        for p in data["meta"].get("placeOnlyPlaces", []):
            for slug, o, ri, n in p["cells"]:
                ok = in_place(p["place"]) and prov_ok(slug)
                yield False, s["order"][o], s["roles"][ri], n, ok


def _facets(data: dict, s: dict) -> tuple[list, list]:
    """Origin and role counts, each value under every other filter but its own dimension."""
    origins = dict.fromkeys(s["order"], 0)
    roles = dict.fromkeys(s["roles"], 0)
    for _, origin, role, n, ok in _placed(data, s):
        if not ok:
            continue
        if role in s["role_on"] and origin in origins:
            origins[origin] += n
        if origin in s["origins"] and role in roles:
            roles[role] += n
    return list(origins.values()), list(roles.values())


def _recount(data: dict, s: dict) -> dict:
    """The four composition parts by direct count, without the JavaScript model."""
    _, prov_ok, time_ok, _ = _tests(data, s)
    place_date = place_only = 0
    for dated, origin, role, n, ok in _placed(data, s):
        if ok and origin in s["origins"] and role in s["role_on"]:
            if dated:
                place_date += n
            else:
                place_only += n
    time_set = s["from"] is not None or s["to"] is not None
    date_only = neither = 0
    if not s["placed_only"]:
        for slug, u in data["meta"]["unplacedBy"].items():
            if not prov_ok(slug):
                continue
            dated = sum(u.get("years", {}).values())
            date_only += sum(
                c for y, c in u.get("years", {}).items() if time_ok(int(y))
            )
            if not time_set:
                neither += u["n"] - dated - u.get("placeOnly", 0)
    return {
        "placeDate": place_date,
        "dateOnly": date_only,
        "placeOnly": place_only,
        "neither": neither,
    }


def test_total_is_the_sum_of_the_four_parts(golden: dict) -> None:
    for name, snap in golden.items():
        for phase in ("cold", "warm"):
            c = snap[phase]["composition"]
            assert snap[phase]["total"] == pytest.approx(sum(c.values()), abs=1e-6), (
                name,
                phase,
            )


def test_explore_collection_totals_match_the_selected_scope(golden: dict) -> None:
    scopes = {"date-only": "dateOnly", "place-only": "placeOnly"}
    for name, query in _states().items():
        scope = parse_qs(query).get("part", [None])[0]
        for phase in ("cold", "warm"):
            snap = golden[name][phase]
            expected = snap["composition"][scopes[scope]] if scope else snap["total"]
            assert snap["exploreTotal"] == pytest.approx(expected), (name, phase)


def test_composition_equals_an_independent_recount(golden: dict, export: dict) -> None:
    exact = 0
    for name, query in _states().items():
        warm = golden[name]["warm"]
        if warm["approx"]:
            continue
        exact += 1
        got = {k: round(v, 6) for k, v in warm["composition"].items()}
        assert got == _recount(export, _selection(query, export["meta"])), name
    # A model that turns every state into an estimate must fail here, not pass by skipping.
    assert exact, "no exact state to recount"


def test_facet_counts_equal_an_independent_recount(golden: dict, export: dict) -> None:
    """Each origin and role value counted under every other filter, never under its own."""
    checked = 0
    for name, query in _states().items():
        warm = golden[name]["warm"]
        origins, roles = _facets(export, _selection(query, export["meta"]))
        for key, want in (("origin", origins), ("role", roles)):
            got, est = warm[f"{key}Counts"], warm[f"{key}Approx"]
            for i, n in enumerate(want):
                if est[i]:
                    continue
                checked += 1
                assert got[i] == pytest.approx(n, abs=1e-6), (name, key, i)
    assert checked, "no exact facet value to recount"


COUNTS = ("composition", "total", "originCounts", "roleCounts", "providerCounts")
FLAGS = ("approx", "originApprox", "roleApprox", "providerApprox")


def test_counts_do_not_depend_on_bin_files(golden: dict, export: dict) -> None:
    """With the joint cells in bins.json every count is exact before any bin file arrives:
    cold equals warm and nothing is flagged as an estimate, so no number changes when a drawer
    opens."""
    assert all("cells" in b for b in export["bins"]), "bins.json without joint cells"
    for name, snap in golden.items():
        cold, warm = snap["cold"], snap["warm"]
        for key in COUNTS:
            assert cold[key] == warm[key], (name, key)
        for key in FLAGS:
            for phase in (cold, warm):
                flag = phase[key]
                assert not (any(flag) if isinstance(flag, list) else flag), (name, key)


def test_mark_counts_equal_their_origin_columns(golden: dict) -> None:
    """A geographic unit's count is the sum of its origin counts in whole records."""
    for name, snap in golden.items():
        for win, marks in snap["marks"].items():
            for key, n, o in marks["units"]:
                assert n == int(n) and all(x == int(x) for x in o), (name, win, key)
                assert sum(o) == n, (name, win, key, n, o)


def test_cold_estimates_are_flagged(golden: dict) -> None:
    """Where a cold value differs from the loaded one, it is flagged as an estimate."""
    for name, snap in golden.items():
        cold, warm = snap["cold"], snap["warm"]
        diff = abs(cold["total"] - warm["total"])
        assert cold["approx"] or diff < 1e-6, (name, "total")
        for key in ("origin", "role"):
            for i, (c, w) in enumerate(
                zip(cold[f"{key}Counts"], warm[f"{key}Counts"], strict=True)
            ):
                assert cold[f"{key}Approx"][i] or abs(c - w) < 1e-6, (name, key, i)


def test_facet_counts_reconcile_with_the_total(golden: dict, export: dict) -> None:
    meta = export["meta"]
    for name, query in _states().items():
        warm = golden[name]["warm"]
        if warm["approx"] or any(warm["originApprox"]) or warm["providerApprox"]:
            continue
        s = _selection(query, meta)
        c = warm["composition"]
        placed = sum(
            n
            for o, n in zip(s["order"], warm["originCounts"], strict=True)
            if o in s["origins"]
        )
        assert placed == pytest.approx(c["placeDate"] + c["placeOnly"]), name
        if s["providers"] is None:
            assert sum(warm["providerCounts"].values()) == pytest.approx(
                warm["total"]
            ), name


def test_place_filter_takes_the_places_within(golden: dict, export: dict) -> None:
    graz = _states()["graz"].split("=")[1]
    districts = [k for k, p in export["places"].items() if graz in p.get("within", [])]
    own = sum(b["n"] for b in export["bins"] if b["place"] == graz)
    assert districts
    assert golden["graz"]["warm"]["composition"]["placeDate"] > own


def test_legacy_addresses_round_trip() -> None:
    subprocess.run(
        ["node", "--test", str(HARNESS.with_name("state.test.mjs"))],
        check=True,
        timeout=10,
    )


def test_geographic_marks_and_explore_groups() -> None:
    subprocess.run(
        ["node", "--test", str(HARNESS.with_name("views.test.mjs"))],
        check=True,
        timeout=10,
    )
