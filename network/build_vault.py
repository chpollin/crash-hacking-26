"""Generate the entity notes of the knowledge layer in vault/ from the network build in data/network/.

Script pipeline regime: run from the repository root after network/build.py, standard library only.

Reads <network>/records.jsonl with cited.jsonl (statements the graph lacks, cited by field and value; absent in older
builds), entities.jsonl, correspondence.jsonl, hubs.json and summary.json, and the figure index
the data operator's figure index knowledge/figures/index.json (interface FIGURES-01) when it exists, and writes
deterministic, overwritable notes into vault/places, vault/persons, vault/themes, vault/periods and
vault/collections, one map of content per folder, and vault/HOME.md. The hand-maintained files of the vault
(CLAUDE.md, Decision Log.md, decisions/) are never touched. A note in a
generated folder is deleted only when it carries the generated-by marker and is no longer produced, so a
person's own note placed there survives.

Scope, as the NETWORK-01 brief sets it: every entity a Graz Museum record names (places including place
subjects, persons, themes, decade periods), one collection note per provider, and every Wienbibliothek person
with at least MIN_LETTERS letters as sender or addressee.

Note form, as vault/CLAUDE.md defines it: research-vault entity
note (frontmatter, summary, related) with a statements table in the grounded-vault assertion form (claim,
source record, source field, verbatim, origin, status, human verified). Lists are capped at LIST_CAP rows with
the total stated. No preview image is embedded.

Usage: python network/build_vault.py [--network DIR] [--vault DIR] [--figures DIR]
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

NETWORK = Path("data/network")
FIGURES = Path("knowledge/figures")
# Overview figures for HOME, as agreed with the data operator (FIGURES-01).
OVERVIEW = (
    "01-place-and-date.svg",
    "02-completeness.svg",
    "04-decades.svg",
    "05-provider-decade.svg",
    "08-place-sources.svg",
)
VAULT = Path("vault")
GENERATOR = "network/build_vault.py"
MARKER = f"generated-by: {GENERATOR}"
LIST_CAP = 50
CONNECTION_CAP = 30
MIN_LETTERS = 50
GRAZ = "kp:collection/graz-museum"
WB_PERSON = "kp:person/wienbibliothek-im-rathaus/"
ACKNOWLEDGEMENT = "The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at)."
FOLDER = {
    "place": "places",
    "person": "persons",
    "theme": "themes",
    "period": "periods",
    "collection": "collections",
}
TITLE = {
    "place": "Places",
    "person": "Persons",
    "theme": "Themes",
    "period": "Periods",
    "collection": "Collections",
}
FORBIDDEN = re.compile(r'[\\/:*?"<>|#^\[\]\x00-\x1f]')
RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


@dataclass
class Note:
    eid: str
    kind: str
    name: str
    stem: str = ""
    statements: list = field(
        default_factory=list
    )  # first LIST_CAP (statement, record id) in record order
    n_statements: int = 0
    records: dict = field(
        default_factory=dict
    )  # record id -> (title, url, provider), first LIST_CAP
    n_records: int = 0
    by_provider: collections.Counter = field(default_factory=collections.Counter)
    cooccur: collections.Counter = field(default_factory=collections.Counter)


def kind_of(eid: str) -> str:
    return eid.split(":", 1)[1].split("/", 1)[0]


def scope_of(eid: str) -> str | None:
    """Provider slug an entity id or relation key is scoped to; None for periods and authority URIs."""
    if "/gm-" in eid:
        return "graz-museum"
    parts = eid.split(":", 1)[-1].split("/")
    if parts[0] in ("place", "person", "theme") and len(parts) >= 3:
        return parts[1]
    if parts[0] == "key" and len(parts) >= 3:
        return parts[2]
    return None


def file_stem(name: str) -> str:
    """A Windows-valid file stem that also keeps wikilinks intact."""
    stem = (
        re.sub(r"\s+", " ", FORBIDDEN.sub("", name)).strip(" .")[:120].strip(" .")
        or "unnamed"
    )
    return f"{stem}_" if stem.lower() in RESERVED else stem


def cell(text: object) -> str:
    return str(text).replace("\n", " ").replace("|", "\\|")


def alias(text: str) -> str:
    return re.sub(r"[|\[\]]", "", text)


def quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)  # a JSON string is a valid YAML scalar


def _read_jsonl(path: Path):
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)


def _records(network: Path):
    """Records with the statements of cited.jsonl added; both files are written in the same line order."""
    cited_path = network / "cited.jsonl"
    if not cited_path.exists():
        yield from _read_jsonl(network / "records.jsonl")
        return
    for rec, cited in zip(
        _read_jsonl(network / "records.jsonl"), _read_jsonl(cited_path), strict=True
    ):
        if cited["@id"] != rec["@id"]:
            raise SystemExit(
                f"cited.jsonl is out of step with records.jsonl at {rec['@id']}"
            )
        if cited["kp:statements"]:
            rec = {
                **rec,
                "kp:statements": rec["kp:statements"] + cited["kp:statements"],
            }
        yield rec


def _select(
    network: Path, entities: dict
) -> tuple[dict[str, Note], collections.Counter, dict]:
    """Pick the entities that get a note and fill them in one pass over records.jsonl."""
    letters: collections.Counter = collections.Counter()
    corr: dict[str, list] = collections.defaultdict(list)
    for row in _read_jsonl(network / "correspondence.jsonl"):
        sender, addressee, n = (
            row["kp:source"],
            row["kp:target"],
            row["kp:letters"],
        )  # kp:correspondence runs sender -> addressee
        letters[sender] += n
        letters[addressee] += n
        corr[sender].append(("sent to", addressee, n))
        corr[addressee].append(("received from", sender, n))
    wanted = {
        e for e, n in letters.items() if kind_of(e) == "person" and n >= MIN_LETTERS
    }  # correspondents, whether their id is a provider string or an authority join
    wanted |= {e for e in entities if kind_of(e) == "collection"}
    for rec in _records(
        network
    ):  # first pass: every entity the Graz Museum slice names
        if rec["schema:provider"] == GRAZ:
            wanted |= {s["kp:object"] for s in rec["kp:statements"]}
    notes = {
        e: Note(e, kind_of(e), entities[e]["schema:name"])
        for e in sorted(wanted)
        if e in entities
    }
    for rec in _records(network):
        rid, prov = rec["@id"], rec["schema:provider"]
        objs = {s["kp:object"] for s in rec["kp:statements"]}
        touched = [notes[o] for o in sorted(objs | {prov}) if o in notes]
        for note in touched:
            note.n_records += 1
            note.by_provider[prov] += 1
            if len(note.records) < LIST_CAP:
                note.records[rid] = (rec["schema:name"], rec.get("schema:url"), prov)
            if note.kind != "collection":
                note.cooccur.update(o for o in objs if o != note.eid)
        for s in rec["kp:statements"]:
            note = notes.get(s["kp:object"])
            if note:
                note.n_statements += 1
                if len(note.statements) < LIST_CAP:
                    note.statements.append((s, rid, rec["schema:name"]))
    return notes, letters, corr


def _assign_stems(notes: dict[str, Note]) -> None:
    taken: dict[tuple[str, str], str] = {}
    for note in sorted(notes.values(), key=lambda n: n.eid):
        stem = file_stem(note.name)
        if (note.kind, stem.lower()) in taken:
            stem = file_stem(f"{note.name} ({note.eid.rsplit('/', 1)[-1]})")
        taken[(note.kind, stem.lower())] = note.eid
        note.stem = stem


def link(notes: dict[str, Note], entities: dict, eid: str) -> str:
    note = notes.get(eid)
    if note:
        return f"[[{FOLDER[note.kind]}/{note.stem}|{alias(note.name)}]]"
    return entities.get(eid, {}).get("schema:name", eid)


def _frontmatter(note: Note, entity: dict, tags: list[str]) -> list[str]:
    lines = [
        "---",
        f"type: {note.kind}",
        f"kp-id: {quoted(note.eid)}",
        f"tags: [{', '.join(tags)}]",
        "status: generated",
    ]
    same = entity.get("schema:sameAs", [])
    if same:
        lines.append("same-as:")
        for s in same:
            lines += [
                f"  - id: {quoted(s['@id'])}",
                f"    origin: {s.get('kp:origin')}",
                f"    status: {s.get('kp:status')}",
            ]
    else:
        lines.append("same-as: []")
    lines += ["human-verified: false", MARKER, "---", ""]
    return lines


def _scope_tag(note: Note) -> str:
    if note.eid.startswith(WB_PERSON):
        return "wienbibliothek"
    if note.kind == "period":
        return "kulturpool"
    return "graz-museum"


def _entity_note(
    note: Note, notes: dict, entities: dict, corr: dict, letters: collections.Counter
) -> str:
    entity = entities[note.eid]
    lines = _frontmatter(note, entity, [note.kind, _scope_tag(note)])
    lines += [
        f"# {note.name}",
        "",
        "> [!info] Generated note",
        f"> Built by `{GENERATOR}` from Kulturpool metadata (CC0). Do not edit; record a correction as a decision note, see [[CLAUDE#Corrections]].",
        "",
    ]
    providers = ", ".join(
        f"{link(notes, entities, p)} {n}"
        for p, n in sorted(note.by_provider.items(), key=lambda kv: (-kv[1], kv[0]))
    )
    lines += [
        "## Summary",
        "",
        f"{note.kind.capitalize()} `{note.eid}`, named in {note.n_statements} statements of {note.n_records} records ({providers}).",
    ]
    if note.kind == "period":
        lines.append(
            f"Decade bin {entity.get('kp:begin')} to {entity.get('kp:end')}, assigned to records whose time span lies within at most ten years (rules `decade-bin`, `decade-bin-created`, or the graph's kp:timeSpan). A decade links no records in the network; the cube's time axis shows them."
        )
    for s in entity.get("schema:sameAs", []):
        lines.append(
            f"Same as <{s['@id']}> (origin {s.get('kp:origin')}, {s.get('kp:status')})."
        )
    lines += [
        "",
        "## Statements",
        "",
        "| Claim | Source record | Source field | Verbatim | Origin | Status | Human verified |",
        "|---|---|---|---|---|---|---|",
    ]
    for s, rid, title in note.statements:
        claim = f"{title} — {s['kp:predicate']} — {note.name}"
        lines.append(
            f"| {cell(claim)} | `{rid}` | {s['kp:sourceField']} | `{cell(s['kp:verbatim'])}` | {s['kp:origin']} | {s['kp:status']} | {'yes' if s.get('kp:humanVerified') else 'no'} |"
        )
    if note.n_statements > LIST_CAP:
        lines.append(
            f"\n{LIST_CAP} of {note.n_statements} statements shown. The network build for [[HOME]] holds the full set in `records.jsonl` and, where present, `cited.jsonl`. Join the two by record ID."
        )
    lines += ["", *_records_section(note, notes, entities)]
    lines += ["## Connections", ""]
    top = sorted(note.cooccur.items(), key=lambda kv: (-kv[1], kv[0]))
    for eid, n in top[:CONNECTION_CAP]:
        lines.append(
            f"- {link(notes, entities, eid)} ({kind_of(eid)}), {n} shared records"
        )
    if len(top) > CONNECTION_CAP:
        lines.append(f"- {len(top) - CONNECTION_CAP} further co-occurring entities")
    if not top:
        lines.append("- none")
    if note.kind == "person" and note.eid in corr:
        lines += [
            "",
            "## Correspondents",
            "",
            f"{letters[note.eid]} letters as sender or addressee, by the rule `letter-edge`.",
            "",
        ]
        rows = sorted(corr[note.eid], key=lambda r: (-r[2], r[0], r[1]))
        for direction, other, n in rows[:CONNECTION_CAP]:
            lines.append(f"- {direction} {link(notes, entities, other)}, {n} letters")
        if len(rows) > CONNECTION_CAP:
            lines.append(f"- {len(rows) - CONNECTION_CAP} further correspondents")
    lines += ["", "## Related", "", f"- [[{TITLE[note.kind]} MOC]]", "- [[HOME]]", ""]
    return "\n".join(lines)


def _records_section(note: Note, notes: dict, entities: dict) -> list[str]:
    lines = ["## Records", ""]
    for rid, (title, url, prov) in note.records.items():
        shown = (
            f"[{alias(title) or 'untitled'}]({url})"
            if url
            else alias(title) or "untitled"
        )
        lines.append(
            f"- {shown}, Kulturpool id `{rid.rsplit('/', 1)[-1]}`, {link(notes, entities, prov)}"
        )
    if note.n_records > LIST_CAP:
        lines.append(f"- {LIST_CAP} of {note.n_records} records shown")
    return [*lines, ""]


def _collection_note(
    note: Note, notes: dict, entities: dict, summary: dict, hubs: list, figures: list
) -> str:
    entity = entities[note.eid]
    lines = _frontmatter(note, entity, ["collection", "kulturpool"])
    stats = summary["providers"].get(note.eid, {})
    complete = [
        v.get("complete")
        for k, v in summary["inputs"].items()
        if k.startswith(note.eid.split("/", 1)[1])
    ]
    lines += [
        f"# {note.name}",
        "",
        "> [!info] Generated note",
        f"> Built by `{GENERATOR}`. Metadata from Kulturpool, published as open data under CC0; no preview images are shown here.",
        "",
    ]
    lines += [
        "## Summary",
        "",
        f"Holding institution: {note.name}. Aggregator: Kulturpool (https://kulturpool.at). Collection id `{note.eid}`.",
    ]
    lines.append(
        f"{stats.get('records', 0)} OPEN records read{'' if all(complete) else ', harvest file partial at build time'}."
    )
    lines += ["", "## Statements and relations", "", "| Count | Value |", "|---|---|"]
    for k, v in sorted(stats.items()):
        if k != "records":
            lines.append(f"| {cell(k)} | {v} |")
    for k, v in sorted(summary["relations_by_provider"].get(note.eid, {}).items()):
        lines.append(f"| relations {cell(k)} | {v} |")
    lines += [
        "",
        "## Hubs",
        "",
        f"Keys shared by more than {summary['specific_threshold']} records of this collection, kept as entity nodes and not expanded into record pairs.",
        "",
    ]
    own = [
        h for h in hubs if scope_of(h["kp:entities"][0]) == note.eid.split("/", 1)[1]
    ]
    for h in own[:20]:
        lines.append(
            f"- {link(notes, entities, h['kp:entities'][0])} ({h['kp:relationType']}), {h['records']} records"
        )
    if not own:
        lines.append("- none")
    lines += [""]
    if figures:
        lines += _figure_lines(figures)
    lines += [
        *_records_section(note, notes, entities),
        "## Related",
        "",
        "- [[Collections MOC]]",
        "- [[HOME]]",
        "",
    ]
    return "\n".join(lines)


def _moc(kind: str, notes: list[Note]) -> str:
    lines = [
        "---",
        "type: moc",
        f"tags: [moc, {kind}]",
        "status: generated",
        MARKER,
        "---",
        "",
        f"# {TITLE[kind]} MOC",
        "",
    ]
    lines += [f"{len(notes)} generated {FOLDER[kind]} notes.", ""]
    lines += [
        f"- [[{FOLDER[kind]}/{n.stem}|{alias(n.name)}]], {n.n_records} records"
        for n in sorted(notes, key=lambda n: (n.name.lower(), n.eid))
    ]
    return "\n".join([*lines, "", "## Related", "", "- [[HOME]]", ""])


def _built_from(summary: dict) -> str:
    """The build the counts of HOME belong to, so a reader never takes a sample for the full holdings."""
    graphs = summary.get("source_graph") or []
    inputs = summary.get("inputs", {})
    source = (
        "the merged graph " + ", ".join(f"`{g}`" for g in graphs)
        if graphs
        else f"the {summary.get('mode', 'unknown')} input ({len(inputs)} files), not from a merged graph"
    )
    records = sum(p.get("records", 0) for p in summary.get("providers", {}).values())
    return (
        f"Built on {summary.get('built', 'an unrecorded date')} from {source}, {records} records. "
        "Each collection count gives the number of distinct catalogue records in this build."
    )


def _home(notes: dict[str, Note], summary: dict, figures: list) -> str:
    collections_ = sorted(
        (n for n in notes.values() if n.kind == "collection"), key=lambda n: n.name
    )
    counts = collections.Counter(n.kind for n in notes.values())
    lines = [
        "---",
        "type: vault-organisation",
        "tags: [hub, kulturpool]",
        "status: generated",
        MARKER,
        "---",
        "",
        "# HOME",
        "",
    ]
    lines += [
        f"This project vault covers the collections in the network build below, the entities named by its Graz Museum records, and correspondents with at least {MIN_LETTERS} letters recorded across sender and addressee roles. Each statement row gives the catalogue record, source field and wording. [[CLAUDE]] explains the evidence and [[Decision Log]] records the design decisions.",
        "",
        _built_from(summary),
        "",
        "## Collections",
        "",
        "Records come from Kulturpool (https://kulturpool.at), metadata under CC0, held by these institutions:",
        "",
    ]
    lines += [
        f"- [[collections/{n.stem}|{alias(n.name)}]], {summary['providers'].get(n.eid, {}).get('records', 0)} records"
        for n in collections_
    ]
    if figures:
        figure_lines = _figure_lines(figures)
        if scope := figures[0].get("scope"):
            figure_lines[2:2] = [f"These overview figures use {scope}.", ""]
        lines += ["", *figure_lines[:-1]]
    lines += ["", "## Maps of content", ""]
    lines += [
        f"- [[{TITLE[k]} MOC]], {counts[k]} notes"
        for k in ("place", "person", "theme", "period", "collection")
    ]
    lines += [
        "",
        "## Operations",
        "",
        "- [[CLAUDE]], rules, note form and corrections",
        "- [[Decision Log]]",
    ]
    lines += ["", "## Acknowledgement", "", ACKNOWLEDGEMENT, ""]
    return "\n".join(lines)


def _copy(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    if not dest.exists() or dest.read_bytes() != data:
        dest.write_bytes(data)


def _figures(vault: Path, figures: Path) -> tuple[list, dict, list]:
    """Copy the data operator's figures into vault/figures and return (overview, per index key, missing).

    Interface FIGURES-01: knowledge/figures/index.json with "overview" and "collections" ({"kp:collection/<slug>":
    [{"file", "title", "caption"}]}), paths relative to knowledge/figures. HOME shows the OVERVIEW subset. Obsidian
    cannot reach files outside the vault root, so the figures are copied (generated, unversioned)."""
    index_path = figures / "index.json"
    if not index_path.exists():
        return [], {}, [str(index_path)]
    index = json.loads(index_path.read_text(encoding="utf-8"))
    missing: list[str] = []

    def take(items: list) -> list:
        kept = []
        for item in items:
            src = figures / item["file"]
            if not src.exists():
                missing.append(str(src))
                continue
            _copy(src, vault / "figures" / item["file"])
            kept.append(item)
        return kept

    overview = take(
        [i for i in index.get("overview", []) if Path(i["file"]).name in OVERVIEW]
    )
    if index.get("stage") and index.get("material"):
        overview = [
            {**item, "scope": f"{index['stage']} ({index['material']})"}
            for item in overview
        ]
    per_collection = {
        key: take(items) for key, items in sorted(index.get("collections", {}).items())
    }
    return overview, per_collection, missing


def _figure_lines(items: list) -> list[str]:
    lines = ["## Figures", ""]
    for item in items:
        lines += [
            f"![[figures/{item['file']}]]",
            "",
            f"{item.get('title', '')} {item.get('caption', '')}".strip(),
            "",
        ]
    return lines


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="\n")


def build_vault(network: Path, vault: Path, figures: Path = FIGURES) -> dict:
    for name in (
        "records.jsonl",
        "entities.jsonl",
        "correspondence.jsonl",
        "hubs.json",
        "summary.json",
    ):
        if not (network / name).exists():
            raise SystemExit(
                f"{network / name} is missing; run python network/build.py first"
            )
    entities = {e["@id"]: e for e in _read_jsonl(network / "entities.jsonl")}
    summary = json.loads((network / "summary.json").read_text(encoding="utf-8"))
    hubs = json.loads((network / "hubs.json").read_text(encoding="utf-8"))["hubs"]
    notes, letters, corr = _select(network, entities)
    overview, per_collection, missing = _figures(vault, figures)
    _assign_stems(notes)
    written: set[Path] = set()
    for note in notes.values():
        path = vault / FOLDER[note.kind] / f"{note.stem}.md"
        text = (
            _collection_note(
                note,
                notes,
                entities,
                summary,
                hubs,
                per_collection.get(note.eid, []),
            )
            if note.kind == "collection"
            else _entity_note(note, notes, entities, corr, letters)
        )
        _write(path, text)
        written.add(path)
    by_kind = collections.defaultdict(list)
    for note in notes.values():
        by_kind[note.kind].append(note)
    for kind, folder in FOLDER.items():
        path = vault / folder / f"{TITLE[kind]} MOC.md"
        _write(path, _moc(kind, by_kind[kind]))
        written.add(path)
    _write(vault / "HOME.md", _home(notes, summary, overview))
    removed = 0
    for folder in FOLDER.values():
        for path in sorted((vault / folder).glob("*.md")):
            if path not in written and MARKER in path.read_text(encoding="utf-8"):
                path.unlink()
                removed += 1
    return {
        "notes": dict(
            sorted(collections.Counter(n.kind for n in notes.values()).items())
        ),
        "removed_stale": removed,
        "figures": {
            "overview": len(overview),
            "collections": sum(map(len, per_collection.values())),
            "missing": missing,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--network", type=Path, default=NETWORK)
    ap.add_argument("--vault", type=Path, default=VAULT)
    ap.add_argument("--figures", type=Path, default=FIGURES)
    args = ap.parse_args()
    result = build_vault(args.network, args.vault, args.figures)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
