"""Survey which relations between records the harvested data support, how often and on what basis.

Reads the OPEN search documents in data/open/*.jsonl.gz and the Graz Museum EDM slice in
data/graz-museum/records/, and writes data/network/survey.json plus a Markdown summary on stdout.
A relation candidate is a key that two records can share (a creator, a place label, a subject URI, ...)
or an explicit link a record states. For each candidate and source it counts the records carrying the key,
the distinct keys, the keys shared by two or more records, the record pairs those keys imply, and the pairs
coming from specific keys (shared by at most SPECIFIC records), because a key every record carries links
everything and says nothing.

Files still being written by the harvest are read up to their last complete line and marked partial.

Usage: python network/survey.py [--limit N]
"""

import argparse
import collections
import gzip
import json
import re
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

OPEN = Path("data/open")
GRAZ = Path("data/graz-museum/records")
OUT = Path("data/network/survey.json")
SPECIFIC = 50  # a key shared by more records than this is treated as a hub, not a specific link

# Placeholders cataloguers use for "no value"; they must never link records.
PLACEHOLDERS = {
    "",
    "unbekannt",
    "o.o.",
    "[s.l.]",
    "s.l.",
    "[o.o.]",
    "o. o.",
    "ohne ort",
    "unknown",
    "n.n.",
    "o.t",
    "o.t.",
    "anonym",
    "anonymous",
    "ohne angabe",
    "[ohne jahresangabe]",
}
LETTER_WORDS = (
    "Brief",
    "Briefe",
    "Postkarte",
    "Korrespondenzkarte",
    "Billett",
    "Visitenkarte",
    "Ansichtskarte",
    "Telegramm",
    "Karte",
)
NAME_LIKE = re.compile(
    r"^[^,\d()]+, [^,\d()]+$"
)  # "Surname, Forename" as catalogues write persons
ROLE = re.compile(r"\s*\((?:[^()]*)\)\s*$")  # trailing role such as "(Fotograf)"
SERIES = re.compile(
    r"\b(?:Nr\.|Heft|Bd\.|Band|Teil|Blatt|Folge|Jg\.|Jahrgang|Lieferung)\s*\d+",
    re.IGNORECASE,
)
YEAR_SECONDS = 31556952


def norm(value):
    value = ROLE.sub("", str(value)).strip()
    return value.strip("[]").strip()


def usable(value):
    return norm(value).lower() not in PLACEHOLDERS


def read_jsonl_gz(path, limit=None):
    """Yield documents; stop quietly at a truncated tail. Returns via StopIteration value whether complete."""
    count = 0
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    doc = json.loads(line)
                except json.JSONDecodeError:
                    return False
                yield doc
                count += 1
                if limit and count >= limit:
                    return False
    except (EOFError, zlib.error, OSError):
        return False
    return True


def year(ts):
    return None if ts is None else 1970 + ts / YEAR_SECONDS


def keys_of(doc):
    """Relation keys of one search document, as {candidate: set of keys}."""
    keys = collections.defaultdict(set)
    for c in doc.get("creator", []):
        if usable(c):
            keys["creator"].add(norm(c))
    for c in doc.get("contributor", []):
        if usable(c):
            keys["contributor"].add(norm(c))
    for p in doc.get("publisher", []):
        if usable(p):
            keys["publisher"].add(norm(p))
    for s in doc.get("spatial", []):
        if usable(s):
            keys["spatial"].add(norm(s))
    for s in doc.get("subject", []):
        if usable(s):
            keys["subject"].add(norm(s))
            if NAME_LIKE.match(norm(s)):
                keys["subject_person"].add(norm(s))
    for p in doc.get("isPartOf", []):
        if usable(p):
            keys["isPartOf"].add(norm(p))
    for t in doc.get("temporal", []):
        if usable(t):
            keys["temporal"].add(norm(t))
    lo, hi = year(doc.get("dateMin")), year(doc.get("dateMax"))
    if lo is not None and hi is not None and hi - lo <= 10:
        keys["decade"].add(int(lo // 10 * 10))
    title = (doc.get("title") or [""])[0]
    m = SERIES.search(title)
    if m:
        keys["series_stem"].add(title[: m.start()].strip(" ,.;:-"))
    if "Preserved Specimen" in doc.get("dcType", []):
        # Specimens: the genus is the first word of the scientific name in the title; a collecting event is
        # one collector on one day, which links the specimens gathered together.
        genus = title.split(" ", 1)[0]
        if genus[:1].isupper() and genus.isalpha():
            keys["taxon_genus"].add(genus)
        if doc.get("dateMin") is not None:
            for c in keys.get("creator", ()):
                keys["collecting_event"].add(f"{c}|{doc['dateMin']}")
    for f in ("iiifManifest", "isShownBy"):
        if doc.get(f):
            keys[f"same_{f}"].add(doc[f])
    if doc.get("isReferencedBy"):
        keys["isReferencedBy"].update(map(str, doc["isReferencedBy"]))
    return keys


def letter_edges(doc):
    """Directed sender -> addressee edges of a letter: creator to name-like subject, kept only when the
    addressee's surname also stands in the title, so the title confirms the catalogue's subject field."""
    title = (doc.get("title") or [""])[0]
    if title.split(" ", 1)[0].rstrip(":") not in LETTER_WORDS:
        return []
    senders = [norm(c) for c in doc.get("creator", []) if usable(c)]
    edges = []
    for s in doc.get("subject", []):
        s = norm(s)
        if NAME_LIKE.match(s) and s.split(",")[0] in title:
            edges += [(a, s) for a in senders if a != s]
    return edges


class Tally:
    def __init__(self):
        self.groups = collections.defaultdict(
            lambda: collections.defaultdict(set)
        )  # candidate -> key -> records
        self.records = 0
        self.letters = collections.Counter()
        self.letter_docs = 0
        self.letter_confirmed = 0

    def add(self, rid, keys):
        self.records += 1
        for cand, ks in keys.items():
            for k in ks:
                self.groups[cand][k].add(rid)

    def summary(self):
        out = {}
        for cand, groups in sorted(self.groups.items()):
            sizes = [len(v) for v in groups.values()]
            shared = [n for n in sizes if n >= 2]
            carriers = set().union(*groups.values()) if groups else set()
            pairs = sum(n * (n - 1) // 2 for n in shared)
            specific = sum(n * (n - 1) // 2 for n in shared if n <= SPECIFIC)
            top = max(groups.items(), key=lambda kv: len(kv[1]))
            out[cand] = {
                "records_with_key": len(carriers),
                "share_with_key": round(len(carriers) / self.records, 3)
                if self.records
                else 0,
                "distinct_keys": len(groups),
                "shared_keys": len(shared),
                "records_linked": len(
                    set().union(*(v for v in groups.values() if len(v) >= 2))
                )
                if shared
                else 0,
                "pairs": pairs,
                "specific_pairs": specific,
                "largest_key": [str(top[0]), len(top[1])],
            }
        if self.letters:
            out["correspondence"] = {
                "letter_documents": self.letter_docs,
                "confirmed_by_title": self.letter_confirmed,
                "distinct_person_pairs": len(self.letters),
                "letters_on_edges": sum(self.letters.values()),
                "pairs_with_3_or_more_letters": sum(
                    1 for v in self.letters.values() if v >= 3
                ),
                "persons": len({p for e in self.letters for p in e}),
            }
        return out


def survey_open(limit):
    results, keymaps = {}, {}
    for path in sorted(OPEN.glob("*.jsonl.gz")):
        tally = Tally()
        gen = read_jsonl_gz(path, limit)
        complete = True
        while True:
            try:
                doc = next(gen)
            except StopIteration as stop:
                complete = bool(stop.value)
                break
            tally.add(doc["id"], keys_of(doc))
            title = (doc.get("title") or [""])[0]
            if title.split(" ", 1)[0].rstrip(":") in LETTER_WORDS:
                tally.letter_docs += 1
                edges = letter_edges(doc)
                if edges:
                    tally.letter_confirmed += 1
                for e in edges:
                    tally.letters[e] += 1
        results[path.name] = {
            "records": tally.records,
            "complete": complete,
            "candidates": tally.summary(),
        }
        keymaps[path.name] = {
            c: set(g)
            for c, g in tally.groups.items()
            if c in ("creator", "spatial", "subject")
        }
    cross = {}
    names = list(keymaps)
    for cand in ("creator", "spatial", "subject"):
        rows = []
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                common = keymaps[a].get(cand, set()) & keymaps[b].get(cand, set())
                if common:
                    rows.append(
                        {
                            "a": a,
                            "b": b,
                            "shared_keys": len(common),
                            "examples": sorted(common)[:8],
                        }
                    )
        cross[cand] = rows
    return results, cross


def place_like(label):
    """Rule for Graz Museum subjects that name a place: '(Graz)' suffix, 'Graz-' district prefix or 'Graz' in label."""
    return "(Graz)" in label or label.startswith("Graz-") or label.endswith(" Graz")


def survey_graz():
    if not GRAZ.exists():
        return {}
    tally = Tally()
    concept_gnd = {}
    for f in sorted(GRAZ.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        cho = d["object"]["metadata"]["aggregatedCHO"]
        keys = collections.defaultdict(set)
        for a in cho.get("creator", []):
            keys["agent_uri"].add(a["id"])
        for p in cho.get("spatial", []):
            keys["place_uri"].add(p["id"])
        for c in cho.get("subject", []):
            label = c["prefLabel"][0]["@value"]
            keys["concept_uri"].add(c["id"])
            concept_gnd[c["id"]] = c.get("exactMatch")
            if c.get("exactMatch"):
                keys["concept_gnd"].add(c["exactMatch"])
            keys["place_subject" if place_like(label) else "theme_subject"].add(c["id"])
        for p in cho.get("isPartOf", []):
            keys["isPartOf"].add(p["@value"])
        lo, hi = year(d["search"].get("dateMin")), year(d["search"].get("dateMax"))
        if lo is not None and hi is not None and hi - lo <= 10:
            keys["decade"].add(int(lo // 10 * 10))
        tally.add(d["search"]["id"], keys)
    summary = tally.summary()
    summary["concepts"] = {
        "distinct": len(concept_gnd),
        "with_gnd_exactMatch": sum(1 for v in concept_gnd.values() if v),
    }
    return {"records": tally.records, "candidates": summary}


def markdown(report):
    lines = []
    for name, res in [("graz-museum EDM", report["graz_edm"]), *report["open"].items()]:
        if not res:
            continue
        flag = "" if res.get("complete", True) else " (partial)"
        lines.append(f"\n## {name}: {res['records']} records{flag}\n")
        lines.append(
            "| candidate | with key | distinct | shared | linked | pairs | specific pairs | largest key |"
        )
        lines.append("|---|---|---|---|---|---|---|---|")
        for cand, s in res["candidates"].items():
            if "records_with_key" not in s:
                continue
            lines.append(
                f"| {cand} | {s['records_with_key']} | {s['distinct_keys']} | {s['shared_keys']} | {s['records_linked']} "
                f"| {s['pairs']} | {s['specific_pairs']} | {s['largest_key'][0][:40]} ({s['largest_key'][1]}) |"
            )
        if "correspondence" in res["candidates"]:
            lines.append(
                f"\ncorrespondence: {json.dumps(res['candidates']['correspondence'])}"
            )
    lines.append("\n## cross-provider shared keys\n")
    for cand, rows in report["cross_provider"].items():
        for r in rows:
            lines.append(
                f"- {cand}: {r['a']} x {r['b']}: {r['shared_keys']} (e.g. {', '.join(map(str, r['examples'][:5]))})"
            )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="read at most N documents per provider file",
    )
    args = ap.parse_args()
    open_res, cross = survey_open(args.limit)
    report = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "specific_threshold": SPECIFIC,
        "graz_edm": survey_graz(),
        "open": open_res,
        "cross_provider": cross,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(markdown(report))


if __name__ == "__main__":
    main()
