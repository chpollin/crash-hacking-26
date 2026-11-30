"""Checks of the cube export built from the stub graph. Runs under pytest or plain python."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "site"))
import build_site_data as bsd

STUB = REPO / "tests" / "site" / "fixtures" / "graph-stub.jsonl"


def _build(graph: Path) -> tuple[dict, Path]:
    out = Path(tempfile.mkdtemp(prefix="cube-test-"))
    return bsd.build(graph, out, 10), out


def _stub_nodes() -> list[dict]:
    return [
        json.loads(line)
        for line in STUB.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _write(nodes: list[dict]) -> Path:
    path = Path(tempfile.mkdtemp(prefix="cube-graph-")) / "g.jsonl"
    path.write_text(
        "".join(json.dumps(n, ensure_ascii=False) + "\n" for n in nodes),
        encoding="utf-8",
    )
    return path


def _bin_records(out: Path) -> list[dict]:
    return [
        r
        for f in sorted((out / "bins").glob("*.json"))
        for r in json.loads(f.read_text(encoding="utf-8"))["records"]
    ]


def test_stub_marker_first_line() -> None:
    first = _stub_nodes()[0]
    assert (
        first["@id"] == "kp:stub"
        and first["@type"] == "kp:StubMarker"
        and first["kp:note"]
    )


def test_counts_are_consistent() -> None:
    res, out = _build(STUB)
    m, bins = res["meta"], res["bins"]
    assert m["stub"] is True
    assert m["records"] == m["placed"] + m["unplaced"]
    assert sum(b["n"] for b in bins) == m["placed"]
    for b in bins:
        assert sum(b["o"]) == b["n"], b
        assert sum(b["r"]) == b["n"], b
        assert sum(b["prov"].values()) == b["n"], b
        assert (out / "bins" / f"{b['id']}.json").exists()
        assert b["place"] in res["places"]
    totals = [sum(b["o"][i] for b in bins) for i in range(len(bsd.ORIGINS))]
    assert totals == [m["origins"][k] for k in m["originOrder"]]
    assert [sum(b["r"][i] for b in bins) for i in range(len(bsd.ROLES))] == m["roles"]
    assert sum(m["roles"]) == m["placed"]
    assert m["acknowledgement"] == bsd.ACKNOWLEDGEMENT
    assert len(_bin_records(out)) == m["placed"]
    for p in res["places"].values():
        assert p["lat"] is not None and p["geoFrom"].startswith(
            "http://www.wikidata.org/entity/Q"
        )


def test_every_record_links_to_kulturpool() -> None:
    _, out = _build(STUB)
    for r in _bin_records(out):
        assert r["kp"] == "https://kulturpool.at/objekte/" + r["id"]
        assert (
            len(r["id"]) == 36
            and r["provider"] == "graz-museum"
            and r["providerName"] == "Graz Museum"
        )
        assert r["retrieved"] and r["rights"]


def test_agent_verbatim_stands_at_span() -> None:
    records = {
        n["schema:identifier"]: n
        for n in _stub_nodes()
        if n.get("@type") == "schema:CreativeWork"
    }
    fields = {}
    harvest = REPO / "data" / "graz-museum" / "records"
    for f in harvest.glob("*.json"):  # source text for the description field
        s = json.loads(f.read_text(encoding="utf-8"))["search"]
        fields[s["id"]] = {"title": s["title"][0], "description": s["description"][0]}
    checked = 0
    for uuid, rec in records.items():
        for s in rec["kp:statements"]:
            if s["kp:origin"] != "llm-agent":
                continue
            a, b = s["kp:span"]
            if s["kp:sourceField"] == "title":
                assert rec["schema:name"][a:b] == s["kp:verbatim"], s
            if uuid in fields:
                assert fields[uuid][s["kp:sourceField"]][a:b] == s["kp:verbatim"], s
            assert (
                s["kp:run"]
                and s["kp:status"] == "proposal"
                and s["kp:humanVerified"] is False
            )
            checked += 1
    assert checked > 0


def test_preview_is_passed_through() -> None:
    """The image rule has one gate, the pipeline's: the exporter shows kp:preview as the graph
    gives it, a URL where the rights allow it and null otherwise, and adds no gate of its own."""
    nodes = _stub_nodes()
    recs = [n for n in nodes if n.get("@type") == "schema:CreativeWork"]
    with_url = next(r for r in recs if r.get("kp:preview"))
    without = next(r for r in recs if r is not with_url)
    without["kp:preview"] = None
    _, out = _build(_write(nodes))
    got = {r["id"]: r["preview"] for r in _bin_records(out)}
    assert got[with_url["schema:identifier"]] == with_url["kp:preview"]
    assert got[without["schema:identifier"]] is None


def test_agent_placement_without_span_is_refused() -> None:
    nodes = json.loads(json.dumps(_stub_nodes()))
    rec = next(
        n
        for n in nodes
        if n.get("@type") == "schema:CreativeWork"
        and any(s["kp:origin"] == "llm-agent" for s in n["kp:statements"])
    )
    stmt = next(s for s in rec["kp:statements"] if s["kp:origin"] == "llm-agent")
    del stmt["kp:span"]
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "kp:span" in str(e)
    else:
        raise AssertionError("agent placement without span was accepted")
    assert bsd.main([str(_write(nodes)), "--out", tempfile.mkdtemp()]) != 0


def test_non_authority_geo_is_refused() -> None:
    nodes = json.loads(json.dumps(_stub_nodes()))
    place = next(n for n in nodes if n.get("@type") == "schema:Place")
    place["schema:geo"]["kp:origin"] = "llm-agent"
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "authority" in str(e)
    else:
        raise AssertionError("model-made coordinates were accepted")


def test_unplaced_by_provider() -> None:
    nodes = json.loads(json.dumps(_stub_nodes()))
    recs = [n for n in nodes if n.get("@type") == "schema:CreativeWork"]
    recs[0]["kp:statements"] = []
    recs[0].pop(
        "kp:placedBy", None
    )  # no place: must not fall back to the institution's seat
    begin = recs[0]["kp:timeSpan"]["kp:begin"]
    del recs[1]["kp:timeSpan"]  # undated: counts in n, not in years
    res, _ = _build(_write(nodes))
    m = res["meta"]
    assert m["unplaced"] == 2 and m["undated"] == 1 and m["placed"] == len(recs) - 2
    ub = m["unplacedBy"]["graz-museum"]
    assert ub["n"] == 2 and ub["years"] == {str(begin): 1}
    assert sum(b["n"] for b in res["bins"]) == m["placed"]


def test_output_is_deterministic() -> None:
    import os

    os.environ["SOURCE_DATE_EPOCH"] = "0"
    try:
        _, a = _build(STUB)
        _, b = _build(STUB)
    finally:
        del os.environ["SOURCE_DATE_EPOCH"]
    files = sorted(p.relative_to(a) for p in a.rglob("*.json"))
    assert files == sorted(p.relative_to(b) for p in b.rglob("*.json"))
    for f in files:
        ta, tb = (
            (a / f).read_text(encoding="utf-8"),
            (b / f).read_text(encoding="utf-8"),
        )
        if f.name == "bins.json":
            ta = ta.replace(str(a), "").replace(str(b), "")
            tb = tb.replace(str(a), "").replace(str(b), "")
        assert ta == tb, f


def test_placement_is_read_from_placed_by() -> None:
    """The exporter positions a record by the graph's kp:placedBy and never chooses itself."""
    nodes = _stub_nodes()
    recs = [n for n in nodes if n.get("@type") == "schema:CreativeWork"]
    rec = next(r for r in recs if len(r["kp:statements"]) > 1)
    coarse = next(
        s for s in rec["kp:statements"] if s["kp:object"] == "kp:place/wd-Q13298"
    )
    rec["kp:placedBy"] = coarse["@id"]  # point at the coarse statement on purpose
    place = next(n for n in nodes if n.get("@id") == "kp:place/wd-Q13298")
    rec["kp:placementLink"] = place["schema:sameAs"][0]["@id"]
    no_ref = recs[-1]
    no_ref.pop("kp:placedBy")
    res, out = _build(_write(nodes))
    r = next(r for r in _bin_records(out) if r["id"] == rec["schema:identifier"])
    assert r["placement"]["place"] == "wd-Q13298"
    assert no_ref["schema:identifier"] not in {r["id"] for r in _bin_records(out)}
    assert res["meta"]["placementRule"] == "kp:placedBy"


def test_current_place_never_places() -> None:
    nodes = _stub_nodes()
    rec = next(n for n in nodes if n.get("@type") == "schema:CreativeWork")
    st = next(s for s in rec["kp:statements"] if s["@id"] == rec["kp:placedBy"])
    st["kp:predicate"] = "kp:currentPlace"
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "kp:currentPlace" in str(e)
    else:
        raise AssertionError("a kp:currentPlace placement must be refused")


def test_placement_origin_is_read_from_the_graph() -> None:
    """The exporter shows the graph's kp:placementOrigin and never recomputes it; records whose
    only place is Graz rest on a label-rule link, so the graph states rule (or llm-agent)."""
    nodes = _stub_nodes()
    stated = {
        n["schema:identifier"]: n["kp:placementOrigin"]
        for n in nodes
        if n.get("kp:placedBy")
    }
    res, out = _build(STUB)
    m = res["meta"]
    assert m["originOrder"] == [
        "institution",
        "authority",
        "llm-agent",
        "rule-link",
        "rule-text",
    ]
    for r in _bin_records(out):
        pl = r["placement"]
        assert pl["origin"] == stated[r["id"]]
        if pl["place"] == "wd-Q13298":
            assert pl["linkOrigin"] == "rule" and pl["origin"] in ("rule", "llm-agent")
            assert pl["originKey"] == (
                "rule-link" if pl["origin"] == "rule" else "llm-agent"
            )
    assert m["origins"]["rule-link"] > 0 and m["origins"]["llm-agent"] > 0
    assert len(m["roleOrder"]) == len(res["bins"][0]["r"]) == 5
    assert len(res["bins"][0]["o"]) == len(m["originOrder"])
    assert sum(m["composition"].values()) == m["records"]
    assert m["composition"]["placeDate"] == m["placed"]


def test_placement_without_or_against_its_origin_is_refused() -> None:
    """A placed record without kp:placementOrigin, or with one stronger than its own statement,
    breaks the contract at the trust boundary and stops the build."""
    for change, word in (
        (lambda r: r.pop("kp:placementOrigin"), "without kp:placementOrigin"),
        (lambda r: r.__setitem__("kp:placementOrigin", "institution"), "stronger"),
    ):
        nodes = _stub_nodes()
        rec = next(
            n
            for n in nodes
            if n.get("kp:placedBy") and n["kp:placementOrigin"] == "llm-agent"
        )
        change(rec)
        try:
            _build(_write(nodes))
        except bsd.Refused as e:
            assert word in str(e)
        else:
            raise AssertionError(f"build must refuse a placement {word}")


def test_unplaced_parts_do_not_overlap() -> None:
    """A placed but undated record counts as placeOnly, never also as neither."""
    nodes = _stub_nodes()
    recs = [n for n in nodes if n.get("@type") == "schema:CreativeWork"]
    del recs[0]["kp:timeSpan"]  # placed, undated
    recs[1]["kp:statements"] = []
    recs[1].pop("kp:placedBy", None)
    del recs[1]["kp:timeSpan"]  # neither
    recs[2]["kp:statements"] = []
    recs[2].pop("kp:placedBy", None)  # dated, no place
    res, _ = _build(_write(nodes))
    m = res["meta"]
    c = m["composition"]
    assert (c["placeOnly"], c["neither"], c["dateOnly"]) == (1, 1, 1)
    ub = m["unplacedBy"]["graz-museum"]
    assert (
        ub["placeOnly"] == 1
        and ub["n"] - sum(ub["years"].values()) - ub["placeOnly"] == 1
    )
    assert sum(c.values()) == m["records"]


def test_rule_origin_is_counted_apart() -> None:
    """A gazetteer-rule statement (origin `rule`) is its own origin, fourth in `o`."""
    nodes = _stub_nodes()
    rec = next(n for n in nodes if n.get("@type") == "schema:CreativeWork")
    for st in rec["kp:statements"]:
        st["kp:origin"] = "rule"
        st["kp:status"] = "proposal"
    rec["kp:placementOrigin"] = "rule"
    rec["kp:placementRuleKind"] = "text"
    res, out = _build(_write(nodes))
    assert (
        sum(b["o"][4] for b in res["bins"]) == res["meta"]["origins"]["rule-text"] == 1
    )
    r = next(r for r in _bin_records(out) if r["id"] == rec["schema:identifier"])
    assert r["placement"]["origin"] == "rule"
    assert r["placement"]["originKey"] == "rule-text"
    rec.pop("kp:placementRuleKind")
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "kp:placementRuleKind" in str(e)
    else:
        raise AssertionError(
            "a rule placement without kp:placementRuleKind must be refused"
        )


def test_record_without_source_or_rights_is_refused() -> None:
    """Every data point is licensed and linked to its source (plan.md › Material)."""
    for key in (
        "schema:url",
        "schema:provider",
        "kp:objectRightsUri",
        "kp:metadataRights",
    ):
        nodes = _stub_nodes()
        rec = next(n for n in nodes if n.get("@type") == "schema:CreativeWork")
        rec.pop(key)
        try:
            _build(_write(nodes))
        except bsd.Refused as e:
            assert key in str(e)
        else:
            raise AssertionError(f"a record without {key} must be refused")
    nodes = _stub_nodes()
    rec = next(n for n in nodes if n.get("kp:preview"))
    rec["kp:objectRightsUri"] = "http://creativecommons.org/licenses/by-nd/4.0/"
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "kp:attribution" in str(e)
    else:
        raise AssertionError("a CC-licensed image without attribution must be refused")


def test_licence_source_and_shared_images_are_exported() -> None:
    """Rights URI, metadata licence and the no-derivatives flag reach every point; records
    sharing one image are marked with the number of records that share it."""
    nodes = _stub_nodes()
    recs = [n for n in nodes if n.get("kp:placedBy") and n.get("kp:timeSpan")]
    a, b = recs[0], recs[1]
    b["kp:preview"] = a["kp:preview"] = a["kp:preview"] or "https://example.org/i.jpg"
    a["kp:objectRightsUri"] = "http://creativecommons.org/licenses/by-nd/4.0/"
    a["kp:attribution"] = "Titel, Urheber, Graz Museum, CC BY-ND 4.0"
    _, out = _build(_write(nodes))
    got = {r["id"]: r for r in _bin_records(out)}
    ra, rb = got[a["schema:identifier"]], got[b["schema:identifier"]]
    assert ra["noDerivatives"] and not rb["noDerivatives"]
    assert ra["sharedImage"] == rb["sharedImage"] >= 2
    assert ra["metadataRights"].endswith("/publicdomain/zero/1.0/")
    assert ra["rightsUri"] == a["kp:objectRightsUri"] and ra["url"] == a["schema:url"]


def test_place_only_list() -> None:
    """The "Nur Ort" part is listed by place with cells of provider, origin slot and role, so the
    page filters it like the map; its places are exported with names, and an undated rule
    placement without a rule kind is refused like a dated one."""
    nodes = _stub_nodes()
    recs = [n for n in nodes if n.get("kp:placedBy")]
    for r in recs[:3]:
        r.pop("kp:timeSpan", None)
    res, _ = _build(_write(nodes))
    m = res["meta"]
    lst = m["placeOnlyPlaces"]
    assert sum(x["n"] for x in lst) == m["composition"]["placeOnly"] == 3
    for x in lst:
        assert x["place"] in res["places"] and sum(c[3] for c in x["cells"]) == x["n"]
        assert all(
            0 <= c[1] < len(m["originOrder"]) and 0 <= c[2] < 5 for c in x["cells"]
        )
    rule = next(r for r in recs[:3] if r["kp:placementOrigin"] == "rule")
    rule.pop("kp:placementRuleKind")
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "kp:placementRuleKind" in str(e)
    else:
        raise AssertionError("an undated rule placement without a kind must be refused")


def test_within_chains_reach_the_country() -> None:
    """Semantic zoom: every street climbs kp:within to a country; every chain member is a drawn
    place and no chain repeats a place."""
    res, _ = _build(STUB)
    places = res["places"]
    streets = [k for k, p in places.items() if p["granularity"] == "street"]
    assert streets
    for k in streets:
        chain = places[k]["within"]
        assert chain and places[chain[-1]]["granularity"] == "country", (k, chain)
    for k, p in places.items():
        assert k not in p["within"] and len(set(p["within"])) == len(p["within"]), k
        for w in p["within"]:
            assert w in places and places[w]["lat"] is not None, (k, w)


def test_record_placed_only_at_graz_stays_at_graz() -> None:
    """kp:within widens aggregation upward only; a record stating just "Graz" is never moved down
    to a finer place."""
    nodes = _stub_nodes()
    graz = "kp:place/wd-Q13298"
    only_graz = {
        n["schema:identifier"]
        for n in nodes
        if n.get("@type") == "schema:CreativeWork"
        and {s["kp:object"] for s in n["kp:statements"]} == {graz}
    }
    assert only_graz
    _, out = _build(STUB)
    for r in _bin_records(out):
        if r["id"] in only_graz:
            assert r["placement"]["place"] == "wd-Q13298", r["id"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)


PIPELINE_SAMPLE = REPO / "tests" / "fixtures" / "pipeline" / "graph-sample.jsonl"


def _sample_states_origin() -> bool:
    """The sample meets the record contract the exporter checks (placement origin, rights URI,
    metadata licence)."""
    if not PIPELINE_SAMPLE.exists():
        return False
    text = PIPELINE_SAMPLE.read_text(encoding="utf-8")
    keys = ("kp:placementOrigin", "kp:objectRightsUri", "kp:metadataRights")
    return all(k in text for k in keys)


def test_exporter_reads_the_pipeline_sample() -> None:
    """The exporter on the pipeline's own fixture, so a contract gap between stage 7 and the
    cube fails here and not on the jury's screen. Skipped until spacetime rebuilds the sample
    with kp:placementOrigin (CURATE-02); then it runs without change."""
    import pytest

    if not _sample_states_origin():
        pytest.skip(
            "graph-sample.jsonl predates the record contract (placement origin, rights "
            "URI, metadata licence); spacetime's rebuild pending"
        )
    res, out = _build(PIPELINE_SAMPLE)
    m = res["meta"]
    assert sum(m["composition"].values()) == m["records"]
    assert (
        m["composition"]["placeDate"] == m["placed"] == sum(b["n"] for b in res["bins"])
    )
    for r in _bin_records(out):
        pl = r["placement"]
        assert pl["originKey"] in m["originOrder"]
        if pl["producer"] and str(pl["producer"]).startswith("rule:gazetteer"):
            assert pl["originKey"] in ("rule-text", "llm-agent"), (r["id"], pl)


def test_placement_link_is_the_records_own() -> None:
    """The drawer's link is the sameAs statement behind the record's kp:placementLink, with its
    producer, never the place's first authority link; an unresolved link is refused."""
    nodes = _stub_nodes()
    rec = next(n for n in nodes if n.get("kp:placedBy"))
    st = next(s for s in rec["kp:statements"] if s["@id"] == rec["kp:placedBy"])
    place = next(n for n in nodes if n.get("@id") == st["kp:object"])
    own = {
        "@id": "https://d-nb.info/gnd/0000000-0",
        "kp:origin": "rule",
        "kp:status": "proposal",
        "kp:producer": "rule:vienna-district-gnd",
    }
    other = {
        "@id": "http://www.wikidata.org/entity/Q1",
        "kp:origin": "authority",
        "kp:status": "proposal",
        "kp:producer": "rule:gnd-sameas-wikidata",
    }
    place["schema:sameAs"] = [other, *place.get("schema:sameAs", []), own]
    for n in nodes:
        if n.get("kp:placedBy") and any(
            s["@id"] == n["kp:placedBy"] and s["kp:object"] == place["@id"]
            for s in n["kp:statements"]
        ):
            n["kp:placementLink"] = own["@id"]
    res, out = _build(_write(nodes))
    r = next(r for r in _bin_records(out) if r["id"] == rec["schema:identifier"])
    link = r["placement"]["link"]
    assert link["uri"] == own["@id"]
    assert link["producer"] == "rule:vienna-district-gnd" and link["origin"] == "rule"
    p = res["places"][bsd.key_of(place["@id"])]
    assert p["sameAs"] == own["@id"]
    assert p["sameAsProducer"] == "rule:vienna-district-gnd"

    # The same authority URI can stand for a different claim on the shared entity.
    st["kp:reconciliationLink"] = own
    place["schema:sameAs"][-1] = {
        "@id": own["@id"],
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:producer": "kulturpool:edm",
    }
    _, out = _build(_write(nodes))
    r = next(r for r in _bin_records(out) if r["id"] == rec["schema:identifier"])
    assert r["placement"]["link"] == link

    rec["kp:placementLink"] = "https://d-nb.info/gnd/does-not-resolve"
    try:
        _build(_write(nodes))
    except bsd.Refused as e:
        assert "kp:placementLink" in str(e)
    else:
        raise AssertionError("an unresolved kp:placementLink must be refused")


S2 = REPO / "data" / "graph" / "S2"
PILOT_RUN = "kp:run/p12-v1-deepseek-v4.1-flash-S2-demo-f8c434af"
EXTENSION_RUN = "kp:run/p12-v1-deepseek-v4.1-flash-S2-extension-f8c434af"
QUALIFIED_PLACE = "rule:qualified-place-label"


def test_s2_placement_link_producers() -> None:
    """Every placed S2 record resolves its kp:placementLink; the producer split as stage 7
    reports it."""
    import pytest

    if not S2.is_dir():
        pytest.skip("data/graph/S2 not present")
    res, out = _build(S2)
    nodes = list(bsd.nodes(bsd.input_files(S2)))
    ids = {node["@id"] for node in nodes}
    has_pilot = PILOT_RUN in ids
    has_extension = EXTENSION_RUN in ids
    has_expansion = any(
        (statement.get("kp:reconciliationLink") or {}).get("kp:producer")
        == QUALIFIED_PLACE
        for node in nodes
        for statement in node.get("kp:statements", [])
    )
    expected = {
        "kulturpool:edm": 1027 + 4 * has_pilot + has_extension,
        "rule:gnd-exact-unique-label": 1668,
        "rule:gnd-provider-region": 130,
        "rule:gnd-sameas-wikidata": 2,
        "rule:gnd-unqualified-name": 110 + 6 * has_extension,
        "rule:vienna-district-gnd": 118,
    }
    if has_expansion:
        expected[QUALIFIED_PLACE] = 24
    assert res["meta"]["linkProducers"] == expected
    placements = {r["id"]: r["placement"] for r in _bin_records(out)}
    if has_pilot:
        pilot_placements = [p for p in placements.values() if p["run"] == PILOT_RUN]
        assert {p["verbatim"] for p in pilot_placements} == {
            "Berlin",
            "Hamburg",
            "Wien",
        }
        assert all(
            p["origin"] == "llm-agent"
            and p["model"] == "deepseek-v4.1-flash"
            and p["status"] == "proposal"
            and not p["humanVerified"]
            and p["linkScope"] == "place"
            for p in pilot_placements
        )
    austria = placements["c8610e0e-42bb-403c-bd39-fa88cc5f6174"]
    assert austria["originKey"] == "rule-link"
    assert austria["link"] == {
        "uri": "https://d-nb.info/gnd/4043271-3",
        "origin": "rule",
        "status": "proposal",
        "producer": "rule:gnd-exact-unique-label",
    }
    graz = placements["b3ffef5e-ac63-4997-944e-919513f4dd57"]
    assert graz["originKey"] == "authority"
    assert graz["link"] == {
        "uri": "https://sws.geonames.org/2778067/",
        "origin": "institution",
        "status": "stated-by-source",
        "producer": "kulturpool:edm",
    }
    paris = placements["cec7acbd-8730-4e0a-bfd8-d31e9e386aed"]
    assert paris["originKey"] == "rule-link"
    assert paris["link"]["origin"] == "institution"
    assert paris["coordinateBridge"] == "rule:municipal-unit-settlement"
