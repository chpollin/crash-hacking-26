"""Metadata Record Graphs for candidate relation types on the EDM samples.

Method after Phillips, Zavalina and Tarver (2019, https://doi.org/10.23106/dcmi.952141695): records are nodes, and
two records share an undirected edge when they carry an exact-match value in the same element. One graph is built
per candidate edge type. For each graph this script reports nodes with the element, unconnected nodes, edges,
density, average degree, the degree distribution, Qlink mean (degree divided by the maximum degree), the
standardised entropy of the element's values, the size of the largest connected component and the number of
components that span more than one provider.

Each edge type is measured twice: raw (exact match on every value) and filtered, after removing placeholder values
and generic values. A value is generic when it is carried by at least GENERIC_SHARE of the records of one provider
that has at least GENERIC_MIN_RECORDS records in the sample (a collection name such as "Fotografie", a place every
record of a provider names). The excluded values are written to the output so the exclusion can be reviewed.

Exact match follows the paper, with two deviations recorded here: labels are compared after trimming whitespace,
and URIs after unifying http/https and dropping a trailing slash, because the same GND URI appears in both forms.
URIs containing "placeholder" are record-local stand-ins and never link records.

Input: data/samples/<stage>.jsonl (one export record per line, {"kp_id", "content": EDM aggregation}) or, for S3,
the directory data/samples/S3/ of gzipped export files. Output: data/network/record_graph_<stage>.json and
network/figures/record_graph_<stage>_degree.png.

Usage: python network/record_graph.py S1 [S2 ...] [--no-plot]
"""

import argparse
import collections
import gzip
import json
import math
import re
import sys
from pathlib import Path

SAMPLES = Path("data/samples")
OUT = Path("data/network")
FIGURES = Path("network/figures")
GENERIC_SHARE = 0.25
GENERIC_MIN_RECORDS = 10
DEGREE_BUDGET = 20_000  # above this sum of group sizes a node's degree is the upper bound sum(n - 1), flagged

PLACEHOLDER = re.compile(
    r"^\[?\s*(o\.?\s?o\.?|o\.?\s?j\.?|s\.\s?l\.?|s\.\s?n\.?|n\.\s?n\.?|unbekannt|unknown|anonym|anonymous|ohne ort|ohne angabe|"
    r"ohne jahresangabe|keine angabe|nicht bekannt|k\.\s?a\.?|-+|\?+)\s*\]?$",
    re.IGNORECASE,
)
# Values that only state that the value is unknown, with a qualifier: "UNBEKANNT (Person)", "Salinenverwaltung (Jahr unbekannt)".
UNKNOWN_QUALIFIED = re.compile(
    r"^(?:unbekannt|unknown|anonym)\b|\((?:[^()]*\s)?(?:unbekannt|unknown)\)$",
    re.IGNORECASE,
)

# Edge type -> (EDM elements, which part of the value). "label" is the literal or prefLabel, "uri" the entity id,
# "authority" an exactMatch or an id that is itself an authority URI, "value" a URI or literal used as a link target.
EDGE_TYPES = {
    "creator_label": (("creator",), "label"),
    "creator_uri": (("creator",), "uri"),
    "subject_label": (("subject",), "label"),
    "subject_uri": (("subject",), "uri"),
    "subject_authority": (("subject",), "authority"),
    "place_label": (("spatial",), "label"),
    "place_uri": (("spatial",), "uri"),
    "isPartOf_label": (("isPartOf",), "label"),
    "relation_value": (("isRelatedTo", "relation", "isReferencedBy"), "value"),
}
# Edge types derived from more than one element, matching the candidates of network/build.py.
DERIVED_TYPES = (
    "place_label_place",
    "place_label_publication",
    "place_uri_place",
    "place_uri_publication",
    "decade",
    "digital_object",
    "collecting_event",
    "correspondence",
)
# Providers whose spatial field names the place of publication or writing; their places get the role
# kp:publicationPlace (knowledge/plan.md, decision of 2026-11-30). The names of the houses, where pipeline/roles.py holds slugs.
PUBLICATION_PLACE_PROVIDERS = frozenset({"Wienbibliothek im Rathaus"})
LETTER_PROVIDERS = frozenset({"Wienbibliothek im Rathaus"})
DATE_FIELDS = ("created", "date", "issued", "temporal")  # order of knowledge/pipeline.md "Time spans"
YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")
AUTHORITY_HOSTS = (
    "d-nb.info/gnd/",
    "sws.geonames.org/",
    "www.geonames.org/",
    "wikidata.org/entity/",
    "vocab.getty.edu/",
)


def norm_uri(uri):
    uri = uri.strip()
    uri = re.sub(r"^https://", "http://", uri)
    return uri.rstrip("/")


def label_of(x):
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        if "@value" in x:
            return x["@value"]
        pl = x.get("prefLabel") or x.get("name")
        if isinstance(pl, list) and pl:
            pl = pl[0]
        if isinstance(pl, dict):
            return pl.get("@value")
        if isinstance(pl, str):
            return pl
    return None


def values(cho, elements, part):
    """Values of one record for an edge type, as a set of strings."""
    out = set()
    for el in elements:
        raw = cho.get(el)
        if raw is None:
            continue
        for x in raw if isinstance(raw, list) else [raw]:
            uri = (
                x.get("id")
                if isinstance(x, dict)
                else (x if isinstance(x, str) and x.startswith("http") else None)
            )
            if uri is not None and "placeholder" in uri:
                uri = None
            if part == "label":
                v = label_of(x)
                if v and not (isinstance(x, str) and x.startswith("http")):
                    out.add(v.strip())
            elif part == "uri":
                if uri:
                    out.add(norm_uri(uri))
            elif part == "authority":
                match = x.get("exactMatch") if isinstance(x, dict) else None
                for m in match if isinstance(match, list) else [match]:
                    if m:
                        out.add(norm_uri(m))
                if uri and any(h in uri for h in AUTHORITY_HOSTS):
                    out.add(norm_uri(uri))
            elif part == "value":
                if uri:
                    out.add(norm_uri(uri))
                elif label_of(x):
                    out.add(label_of(x).strip())
    return {v for v in out if v}


def provider_of(content):
    p = content.get("dataProvider")
    if isinstance(p, list):
        p = p[0] if p else None
    if isinstance(p, dict):
        p = label_of(p) or p.get("id")
    return str(p)


def derived_values(content, cho, provider):
    """Values of the derived edge types for one record."""
    out = {}
    role = "publication" if provider in PUBLICATION_PLACE_PROVIDERS else "place"
    out[f"place_label_{role}"] = values(cho, ("spatial",), "label")
    out[f"place_uri_{role}"] = values(cho, ("spatial",), "uri")
    for field in DATE_FIELDS:
        labels = [label_of(x) for x in _as_list(cho.get(field))]
        years = [int(y) for v in labels if v for y in YEAR.findall(v)]
        if years:
            if max(years) - min(years) <= 10:
                out["decade"] = {f"{min(years) // 10 * 10}s"}
            break
    shown_by = content.get("isShownBy")
    shown_by = shown_by.get("id") if isinstance(shown_by, dict) else shown_by
    if isinstance(shown_by, str) and shown_by:
        out["digital_object"] = {norm_uri(shown_by)}
    types = {label_of(x) for x in _as_list(cho.get("dcType"))}
    if "Preserved Specimen" in types:
        day = next(
            (label_of(x) for x in _as_list(cho.get("date")) if label_of(x)), None
        )
        if day:
            out["collecting_event"] = {
                f"{c} | {day}"
                for c in values(cho, ("creator",), "label")
                if not PLACEHOLDER.match(c)
            }
    title = next((label_of(x) for x in _as_list(cho.get("title")) if label_of(x)), "")
    if provider in LETTER_PROVIDERS:
        from survey import (
            letter_edges,
        )  # survey's rule: sender in creator, addressee in subject and title

        doc = {
            "title": [title],
            "creator": sorted(values(cho, ("creator",), "label")),
            "subject": sorted(values(cho, ("subject",), "label")),
        }
        out["correspondence"] = {f"{a} -> {b}" for a, b in letter_edges(doc)}
    return out, title


def _as_list(raw):
    if raw is None:
        return []
    return raw if isinstance(raw, list) else [raw]


def example(kept, by_prov, node_id, node_title, node_provider):
    """One real example for an edge type: the value bridging most providers if there is one, else a small shared value."""
    kept = {v: g for v, g in kept.items() if len(g) >= 2}
    bridging = sorted(
        (v for v in kept if len(by_prov[v]) > 1),
        key=lambda v: (-len(by_prov[v]), -len(kept[v]), v),  # the widest bridge first
    )
    small = sorted(
        (v for v in kept if 3 <= len(kept[v]) <= 10), key=lambda v: (len(kept[v]), v)
    )
    pick = (
        bridging or small or sorted(kept, key=lambda v: (len(kept[v]), v)) or [None]
    )[0]
    if pick is None:
        return None
    members, seen = [], set()
    for i in kept[
        pick
    ]:  # one record per provider first, so a bridging example shows the bridge
        if node_provider[i] not in seen:
            seen.add(node_provider[i])
            members.append(i)
    members += [i for i in kept[pick] if i not in members]
    return {
        "value": pick,
        "records": len(kept[pick]),
        "providers": len(by_prov[pick]),
        "members": [[node_id[i], node_title[i], node_provider[i]] for i in members[:3]],
    }


def read_stage(stage):
    path = SAMPLES / f"{stage}.jsonl"
    if path.exists():
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                yield json.loads(line)
        return
    folder = SAMPLES / stage
    for f in sorted(folder.glob("*.jsonl.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                yield json.loads(line)


def entropy(counter):
    """Shannon entropy of the value distribution over all value instances, divided by log of the number of
    instances, so 1 means every instance is unique and 0 means one value everywhere. The paper takes standardised
    entropy from Stvilia et al. (2004) without a formula; this normalisation is our operationalisation."""
    total = sum(counter.values())
    if total <= 1:
        return 0.0
    h = -sum(c / total * math.log(c / total) for c in counter.values())
    return h / math.log(total)


def graph_metrics(groups, n_nodes, node_provider, nodes_with_element):
    """Metrics of the graph whose edges join all members of each group (value -> list of node indices)."""
    groups = [g for g in groups.values() if len(g) >= 2]
    member_of = collections.defaultdict(list)
    for gi, g in enumerate(groups):
        for v in g:
            member_of[v].append(gi)
    degree = [0] * n_nodes
    approx = 0
    for v, gis in member_of.items():
        if len(gis) == 1:
            degree[v] = len(groups[gis[0]]) - 1
            continue
        bound = sum(len(groups[gi]) - 1 for gi in gis)
        if bound > DEGREE_BUDGET:
            degree[v] = bound
            approx += 1
            continue
        nb = set()
        for gi in gis:
            nb.update(groups[gi])
        degree[v] = len(nb) - 1
    parent = list(range(n_nodes))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for g in groups:
        r = find(g[0])
        for v in g[1:]:
            rv = find(v)
            if rv != r:
                parent[rv] = r
    comps = collections.defaultdict(list)
    for v in member_of:
        comps[find(v)].append(v)
    multi = [c for c in comps.values() if len({node_provider[v] for v in c}) > 1]
    edges = sum(degree) // 2
    maxdeg = max(degree) if degree else 0
    hist = collections.Counter(degree)
    return {
        "nodes": n_nodes,
        "nodes_with_element": nodes_with_element,
        "unconnected": sum(1 for d in degree if d == 0),
        "edges": edges,
        "density": round(2 * edges / (n_nodes * (n_nodes - 1)), 6)
        if n_nodes > 1
        else 0,
        "average_degree": round(2 * edges / n_nodes, 2) if n_nodes else 0,
        "max_degree": maxdeg,
        "qlink_mean": round(sum(degree) / (n_nodes * maxdeg), 3) if maxdeg else 0,
        "degree_upper_bound_nodes": approx,
        "components": len(comps),
        "largest_component": max((len(c) for c in comps.values()), default=0),
        "multi_provider_components": len(multi),
        "nodes_in_multi_provider_components": sum(len(c) for c in multi),
        "degree_histogram": {str(k): v for k, v in sorted(hist.items())},
    }


def run(stage):
    node_provider, node_id, node_title = [], [], []
    per_type = {t: [] for t in (*EDGE_TYPES, *DERIVED_TYPES)}
    for rec in read_stage(stage):
        content = rec["content"]
        cho = content.get("aggregatedCHO", {})
        provider = provider_of(content)
        node_provider.append(provider)
        node_id.append(rec.get("kp_id"))
        for t, (els, part) in EDGE_TYPES.items():
            # the shared empty tuple keeps S3 in memory
            per_type[t].append(values(cho, els, part) or ())
        derived, title = derived_values(content, cho, provider)
        node_title.append(title[:120])
        for t in DERIVED_TYPES:
            per_type[t].append(derived.get(t) or ())
    n = len(node_provider)
    prov_size = collections.Counter(node_provider)
    result = {
        "stage": stage,
        "records": n,
        "providers": len(prov_size),
        "generic_share": GENERIC_SHARE,
        "generic_min_records": GENERIC_MIN_RECORDS,
        "edge_types": {},
    }
    for t, vals in per_type.items():
        inst = collections.Counter(v for vs in vals for v in vs)
        groups = collections.defaultdict(list)
        by_prov = collections.defaultdict(collections.Counter)
        for i, vs in enumerate(vals):
            for v in vs:
                groups[v].append(i)
                by_prov[v][node_provider[i]] += 1
        placeholders = {
            v for v in groups if PLACEHOLDER.match(v) or UNKNOWN_QUALIFIED.search(v)
        }
        generic = {}
        for v, pc in by_prov.items():
            if v in placeholders:
                continue
            for p, c in pc.items():
                if (
                    prov_size[p] >= GENERIC_MIN_RECORDS
                    and c / prov_size[p] >= GENERIC_SHARE
                ):
                    generic[v] = {
                        "provider": p,
                        "records": c,
                        "provider_records": prov_size[p],
                    }
                    break
        kept = {
            v: g
            for v, g in groups.items()
            if v not in placeholders and v not in generic
        }
        with_el = sum(1 for vs in vals if vs)
        result["edge_types"][t] = {
            "distinct_values": len(groups),
            "value_instances": sum(inst.values()),
            "entropy": round(entropy(inst), 3),
            "raw": graph_metrics(groups, n, node_provider, with_el),
            "filtered": graph_metrics(
                kept,
                n,
                node_provider,
                sum(1 for vs in vals if any(v in kept for v in vs)),
            ),
            "bridging_values": sorted(
                (
                    [v, len(by_prov[v]), len(g)]
                    for v, g in kept.items()
                    if len(by_prov[v]) > 1
                ),
                key=lambda x: (-x[1], -x[2], x[0]),
            )[:25],
            "bridging_value_count": sum(1 for v in kept if len(by_prov[v]) > 1),
            "example": example(kept, by_prov, node_id, node_title, node_provider),
            "excluded_placeholders": sorted((v, len(groups[v])) for v in placeholders),
            "excluded_generic": dict(
                sorted(generic.items(), key=lambda kv: -kv[1]["records"])
            ),
        }
    return result


def plot(result, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    types = list(result["edge_types"])
    cols = 3
    rows = math.ceil(len(types) / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4 * cols, 3 * rows), squeeze=False)
    for ax, t in zip(
        axes.flat, types, strict=False
    ):  # the grid may hold more axes than types
        for variant, colour in (("raw", "#9aa5b1"), ("filtered", "#1f5f8b")):
            hist = result["edge_types"][t][variant]["degree_histogram"]
            xs = [int(k) for k in hist if int(k) > 0]
            ys = [hist[str(k)] for k in xs]
            if xs:
                ax.scatter(xs, ys, s=8, color=colour, label=variant)
        m = result["edge_types"][t]["filtered"]
        ax.set_title(f"{t}\nunconnected {m['unconnected']}/{m['nodes']}", fontsize=9)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("degree", fontsize=8)
        ax.set_ylabel("records", fontsize=8)
        ax.tick_params(labelsize=7)
    for ax in list(axes.flat)[len(types) :]:
        ax.axis("off")
    axes.flat[0].legend(fontsize=7)
    fig.suptitle(
        f"Degree distribution per edge type, {result['stage']} ({result['records']} records, "
        f"{result['providers']} providers)",
        fontsize=10,
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def table(result):
    lines = [
        f"\n## {result['stage']}: {result['records']} records, {result['providers']} providers\n",
        "| edge type | variant | with element | unconnected | edges | density | avg degree | entropy | largest comp. | multi-provider comps |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for t, r in result["edge_types"].items():
        for variant in ("raw", "filtered"):
            m = r[variant]
            lines.append(
                f"| {t} | {variant} | {m['nodes_with_element']} | {m['unconnected']} | {m['edges']} | {m['density']} "
                f"| {m['average_degree']} | {r['entropy'] if variant == 'raw' else ''} | {m['largest_component']} "
                f"| {m['multi_provider_components']} |"
            )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stages", nargs="+")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    for stage in args.stages:
        result = run(stage)
        (OUT / f"record_graph_{stage}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        if not args.no_plot:
            plot(result, FIGURES / f"record_graph_{stage}_degree.png")
        print(table(result))


if __name__ == "__main__":
    main()
