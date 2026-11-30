"""Measurement of what each enrichment step adds, per sample and provider (SPACETIME-02).

Input: the stage outputs in `data/spacetime/<sample>/` (records, mentions,
resolution, time spans, gazetteer proposals, extract report and the LLM place
statements of stage 5). Output: `report.json` and a short `report.md` beside them.

A record is counted at the first step that gives it a place in a role other
than `kp:currentPlace` (the current place mostly names the holding
institution or a shelfmark, so it is reported apart), and separately at the
first step that gives it such a place with authority coordinates:

| Step | Place | Place with coordinates | Origin |
|---|---|---|---|
| institution label | a non-placeholder place value | - | institution |
| institution URI | - | the value's own authority URI has coordinates | institution, coordinates authority |
| resolved label | - | a registered rule matched the label to an authority with coordinates | institution, link rule (proposal) |
| gazetteer | a resolved place name in title or description | yes, by construction | rule (proposal), coordinates authority |
| LLM | an LLM place statement (frozen benchmark answers) | its place has authority coordinates | llm-agent (proposal), coordinates authority |

The gazetteer share among records without a structured place estimates what
a text step can add where the institution gives no place at all. The LLM step
counts every LLM place, also one that concerns a person or the provenance and
so never positions the record; the graph counts (`placedBy`) say what places.
"""

from __future__ import annotations

import json
from collections import Counter

from pipeline import build
from pipeline._common import read_jsonl, sample_out, write_atomic, write_json
from pipeline.roles import DATE_SEMANTICS, SPATIAL_PUBLICATION, SPATIAL_UNASSIGNED

STEPS = (
    "institution label",
    "institution URI",
    "resolved label",
    "gazetteer",
    "LLM",
)


def _record_flags(sample: str) -> tuple[list[dict], dict]:
    out = sample_out(sample)
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    gazetteer = {row["recordId"] for row in read_jsonl(out / "gazetteer.jsonl")}
    llm_path = out / "extract" / "llm.jsonl"
    llm_rows = list(read_jsonl(llm_path)) if llm_path.exists() else []
    llm = {row["recordId"] for row in llm_rows}
    llm_geo = {row["recordId"] for row in llm_rows if row["hasGeo"] and row["predicate"] != "kp:currentPlace"}
    spans = {row["id"]: row for row in read_jsonl(out / "timespans.jsonl")}
    providers = {row["id"]: (row["provider"], row["providerSlug"]) for row in read_jsonl(out / "records.jsonl")}
    placeholder_mentions, place_mentions, shelfmarks = Counter(), Counter(), Counter()
    flags = []
    for row in read_jsonl(out / "mentions.jsonl"):
        provider, slug = providers[row["id"]]
        f = {
            "id": row["id"],
            "provider": provider,
            "slug": slug,
            "label": False,
            "uriGeo": False,
            "labelGeo": False,
            "current": False,
            "currentGeo": False,
            "onlyPlaceholders": False,
        }
        real = 0
        for mention in row["mentions"]:
            # Placeholder share over spatial and coverage; currentLocation shelfmarks are
            # inventory numbers, not statements about a place, and are counted apart.
            if mention["field"] in ("spatial", "coverage"):
                place_mentions[provider] += 1
                placeholder_mentions[provider] += bool(mention["placeholder"])
            elif mention["placeholder"] == "shelfmark-only":
                shelfmarks[provider] += 1
            resolved = resolution.get(mention["placeKey"] or "") or {}
            if not resolved.get("isPlace"):
                continue
            real += 1
            if mention["predicate"] == "kp:currentPlace":
                f["current"] = True
                f["currentGeo"] |= bool(resolved.get("hasGeo"))
                continue
            f["label"] = True
            if resolved.get("hasGeo"):
                if resolved.get("via") == "institution-uri":
                    f["uriGeo"] = True
                else:
                    f["labelGeo"] = True
        f["onlyPlaceholders"] = bool(row["mentions"]) and real == 0 and any(m["placeholder"] for m in row["mentions"])
        f["gazetteer"] = row["id"] in gazetteer
        f["llm"] = row["id"] in llm
        f["llmGeo"] = row["id"] in llm_geo
        span = spans.get(row["id"], {})
        f["creationField"] = (span.get("creation") or {}).get("kp:sourceField")
        f["creationRule"] = (span.get("creation") or {}).get("kp:producer")
        f["creationRole"] = (span.get("creation") or {}).get("kp:timeRole")
        f["depictedOnly"] = span.get("dateGap") == "depicted-only"
        f["dateGap"] = span.get("dateGap")
        flags.append(f)
    return flags, {
        "placeholder": placeholder_mentions,
        "place": place_mentions,
        "shelfmark": shelfmarks,
    }


def _gains(flags: list[dict]) -> dict:
    n = len(flags)
    place, geo = Counter(), Counter()
    for f in flags:
        if f["label"]:
            place["institution label"] += 1
        elif f["gazetteer"]:
            place["gazetteer"] += 1
        elif f["llm"]:
            place["LLM"] += 1
        if f["uriGeo"]:
            geo["institution URI"] += 1
        elif f["labelGeo"]:
            geo["resolved label"] += 1
        elif f["gazetteer"]:
            geo["gazetteer"] += 1
        elif f["llmGeo"]:
            geo["LLM"] += 1
    without_structured = [f for f in flags if not f["label"]]
    gazetteer_without = sum(1 for f in without_structured if f["gazetteer"])
    time_fields = Counter(f["creationField"] or "none" for f in flags)

    def share(k: int) -> float:
        return round(k / n, 4) if n else 0.0

    return {
        "records": n,
        "steps": [
            {
                "step": step,
                "gainPlace": place[step],
                "gainPlaceShare": share(place[step]),
                "gainPlaceWithCoordinates": geo[step],
                "gainPlaceWithCoordinatesShare": share(geo[step]),
            }
            for step in STEPS
        ],
        "withPlace": sum(1 for f in flags if f["label"] or f["gazetteer"]),
        "withPlaceWithCoordinates": sum(1 for f in flags if f["uriGeo"] or f["labelGeo"] or f["gazetteer"]),
        "withoutPlace": sum(1 for f in flags if not (f["label"] or f["gazetteer"])),
        "withoutPlaceWithCoordinates": sum(1 for f in flags if not (f["uriGeo"] or f["labelGeo"] or f["gazetteer"])),
        "currentPlaceOnly": sum(1 for f in flags if f["current"] and not f["label"] and not f["gazetteer"]),
        "onlyPlaceholderPlaces": sum(1 for f in flags if f["onlyPlaceholders"]),
        "withoutStructuredPlace": len(without_structured),
        "gazetteerAmongWithoutStructuredPlace": gazetteer_without,
        "gazetteerShareAmongWithoutStructuredPlace": round(gazetteer_without / len(without_structured), 4)
        if without_structured
        else 0.0,
        "llmRecords": sum(1 for f in flags if f["llm"]),
        "time": {
            "withCreationSpan": sum(1 for f in flags if f["creationField"]),
            "withCreationSpanShare": share(sum(1 for f in flags if f["creationField"])),
            "creationByField": dict(time_fields.most_common()),
            "creationByRule": dict(Counter(f["creationRule"] for f in flags if f["creationRule"]).most_common()),
            "depictedSpanOnly": sum(1 for f in flags if f["depictedOnly"]),
            "dateGaps": dict(Counter(f["dateGap"] for f in flags if f["dateGap"]).most_common()),
            "byTimeRole": dict(Counter(f["creationRole"] for f in flags if f["creationRole"]).most_common()),
        },
    }


def run(sample: str) -> dict:
    """Write report.json and report.md for a sample and return the report."""
    out = sample_out(sample)
    flags, mention_counts = _record_flags(sample)
    by_provider: dict[str, list[dict]] = {}
    for f in flags:
        by_provider.setdefault(f["provider"], []).append(f)
    slugs = {f["provider"]: f["slug"] for f in flags}
    placeholder_total = sum(mention_counts["placeholder"].values())
    place_total = sum(mention_counts["place"].values())
    stage_reports = {}
    for name in (
        "places-report",
        "timespans-report",
        "reconcile-report",
        "extract-report",
    ):
        path = out / f"{name}.json"
        stage_reports[name] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    report = {
        "sample": sample,
        **_gains(flags),
        "placeholderMentions": placeholder_total,
        "placeMentions": place_total,
        "placeholderShare": round(placeholder_total / place_total, 4) if place_total else 0.0,
        "placeholderShareNote": "placeholder values among spatial and coverage values",
        "currentLocationShelfmarkOnly": sum(mention_counts["shelfmark"].values()),
        "providersSpatialPublication": sorted(p for p, s in slugs.items() if s in SPATIAL_PUBLICATION),
        "providersSpatialUnassigned": sorted(p for p, s in slugs.items() if s in SPATIAL_UNASSIGNED),
        "providersDateSemantics": {p: DATE_SEMANTICS[s] for p, s in sorted(slugs.items()) if s in DATE_SEMANTICS},
        "llm": stage_reports["extract-report"].get("llm", {}),
        **_graph_counts(sample),
        "byProvider": {
            provider: {
                **_gains(items),
                "placeholderShare": round(
                    mention_counts["placeholder"][provider] / mention_counts["place"][provider],
                    4,
                )
                if mention_counts["place"][provider]
                else 0.0,
            }
            for provider, items in sorted(by_provider.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        },
    }
    write_json(out / "report.json", report)
    write_atomic(out / "report.md", _markdown(report))
    return report


def _graph_counts(sample: str) -> dict:
    """Placements by kp:placementOrigin and zoom levels reached, from the built graph's summary.

    The placement origin is the weakest along statement, place link and
    coordinate (knowledge/data-model.md), so it can only be read from the
    merged graph; without a build the keys are empty.
    """
    path = build.GRAPH_OUT / sample / "summary.json"
    totals = json.loads(path.read_text(encoding="utf-8"))["totals"] if path.exists() else {}

    def pick(prefix: str) -> dict:
        return {k.removeprefix(prefix): v for k, v in sorted(totals.items()) if k.startswith(prefix)}

    return {
        "placed": totals.get("placed", 0),
        "placementsByOrigin": pick("placementOrigin:"),
        "placementsByStatementOrigin": pick("placedBy:"),
        "recordsReachingLevel": pick("reachesLevel:"),
    }


def _pct(value: float) -> str:
    return f"{100 * value:.1f} %"


def _markdown(report: dict) -> str:
    lines = [
        f"# Enrichment report {report['sample']}",
        "",
        (
            f"{report['records']} records. A record counts at the first step that gives it a place outside "
            "`kp:currentPlace`, and at the first step that gives it such a place with authority coordinates. "
            "LLM counts the frozen LLM place statements, proposals all."
        ),
        "",
        "| Step | Gain place | Gain place with coordinates |",
        "|---|---|---|",
    ]
    for step in report["steps"]:
        lines.append(
            f"| {step['step']} | {step['gainPlace']} ({_pct(step['gainPlaceShare'])}) | "
            f"{step['gainPlaceWithCoordinates']} ({_pct(step['gainPlaceWithCoordinatesShare'])}) |"
        )
    time = report["time"]
    lines += [
        "",
        (
            f"- With place: {report['withPlace']}; with coordinates: {report['withPlaceWithCoordinates']}; "
            f"without place: {report['withoutPlace']} (current place only: {report['currentPlaceOnly']}, "
            f"only placeholders: {report['onlyPlaceholderPlaces']})."
        ),
        (
            f"- Placeholder share of spatial and coverage values: {_pct(report['placeholderShare'])}; "
            f"currentLocation values that are only a shelfmark: {report['currentLocationShelfmarkOnly']}."
        ),
        (
            f"- Gazetteer among records without structured place: {report['gazetteerAmongWithoutStructuredPlace']} "
            f"of {report['withoutStructuredPlace']} ({_pct(report['gazetteerShareAmongWithoutStructuredPlace'])})."
        ),
        (
            f"- Time span (creation, or collecting for flagged providers): {time['withCreationSpan']} ({_pct(time['withCreationSpanShare'])}), by field "
            f"{time['creationByField']}; depicted span only: {time['depictedSpanOnly']}; without a primary span: {time['dateGaps']}."
        ),
        (
            f"- Spatial read as publication place: {', '.join(report['providersSpatialPublication']) or 'none'}; "
            f"as unassigned place: {', '.join(report['providersSpatialUnassigned']) or 'none'}."
        ),
        f"- Date semantics flagged: {report['providersDateSemantics'] or 'none'}.",
        (
            f"- Placed records (graph): {report['placed']}; by placement origin {report['placementsByOrigin']}; "
            f"records reaching each zoom level: {report['recordsReachingLevel']}."
        ),
        "",
        "| Provider | Records | Place | Coordinates | via URI | via label | via gazetteer | Time span | Placeholder share |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for provider, stats in report["byProvider"].items():
        steps = {s["step"]: s for s in stats["steps"]}
        lines.append(
            f"| {provider} | {stats['records']} | {stats['withPlace']} | {stats['withPlaceWithCoordinates']} | "
            f"{steps['institution URI']['gainPlaceWithCoordinates']} | "
            f"{steps['resolved label']['gainPlaceWithCoordinates']} | "
            f"{steps['gazetteer']['gainPlaceWithCoordinates']} | {stats['time']['withCreationSpan']} | "
            f"{_pct(stats['placeholderShare'])} |"
        )
    lines += [
        "",
        "Data: Kulturpool and the holding institutions named in each record; metadata CC0.",
        "",
    ]
    return "\n".join(lines)
