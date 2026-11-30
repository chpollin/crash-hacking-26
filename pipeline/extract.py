"""Stage 5: places from title, description and subject, first by a deterministic gazetteer, then by the cluster LLM.

Input: `data/spacetime/<sample>/` records, mentions, resolution and entities of
stages 1 to 4. Only records that are not yet placed take part, where placed
means a place statement in a role other than `kp:currentPlace` whose entity
has authority coordinates. The current place is left out because it mostly
names the holding institution (MAK, Salzburg Museum) or a shelfmark.

Gazetteer (`rule:gazetteer-text`, written to `gazetteer.jsonl`): the names of
the places stage 4 resolved with coordinates at granularity settlement or
finer are searched in title, description and subject, exact case and
token-bounded, outside the Graz Museum boilerplate sentence. A name must have
at least four characters, must not be a placeholder, must not stand for two
different places, and must not be in STOPLIST (place names that are also
common German words, collected from the S1/S2 matches). A GND name with a
qualifier, "Herrengasse (Graz)", is searched as "Herrengasse" and counts only
when the qualifier "Graz" occurs in the same record. A building without such
a qualifier ("Künstlerhaus", a GeoNames building) takes as qualifier the
nearest resolved settlement of the sample within BUILDING_RADIUS_KM of its
authority coordinates, so the Vienna "Künstlerhaus" needs "Wien" in the
record; a building with no settlement nearby is not searched.

A match is dropped (and counted by reason in the report) when its context
shows it does not place the object; the patterns come from the agentic reviews of
the S2 gazetteer sample (2026-11-30: 20 false positives in 106 matches, then 8 in
42 further matches), generalised to the class each false match stands for:
- `district-name`: "Wien Umgebung" is a district, not Wien;
- `compound-part`: the second part of a hyphen compound ("Hessen-Darmstadt");
- `person-origin`: "aus/von <Ort>" in a portrait title, "geb./gest. ... in
  <Ort>", "<Ort> geboren", a place after a titled person ("Prof. Eduard
  Novotny, Wien"), an office held at a place ("Bischof Lupus von Regensburg",
  "Lord Mayor of London") and "<Name>, aus <Ort>";
- `quoted-title`: inside a quoted work title ("Eine Nacht in Venedig", „…“,
  "…", »…«), unless the quote opens the field value or is marked
  "(Originaltitel)", which is the object's own title;
- `imprint`: publisher and printer phrases, also after "in" and across the
  "//" separators of a description ("Verlag Franz Schemm in Nürnberg", "Druck //
  Leopold Türkel, Wien", "gedr. in Prag"), a periodical before the place unless
  "in/zu/bei" follows it ("Illustrirte Frauen-Zeitung, Berlin"), plate and edition
  numbers after it ("Josef Weinberger Leipzig (1897, Plattennummer 888)"), and
  citations: a description's "<Ort>[, ]<Jahr>" closing a clause ("Karl Baedeker:
  Konstantinopel … Leipzig, 1905.", "Weinberger, Wien 1899."), "Amsterdam o. J.";
- `provenance`: a place inside or after the name of a holding or owning body
  ("Schatzkammer zu Wien", "Staatl. Kunstsammlungen Dresden", "Israelitischen
  Kultusgemeinde Wien") and donation, purchase and restitution phrases
  ("Geschenk von …", "bei J. M. in London gekauft", "… restituiert");
- `theatre-an-der-wien`: "Theater an der Wien" names the river, not the city;
- `style-reference`: "im Stil von Pompeji";
- `conditional-name`: a name in CONDITIONAL_NAMES whose required context is
  missing ("Münster" is also the common noun for a minster);
- `land-not-city`: a Land name (LAND_NAMES) after a territory word ("des Landes
  Salzburg", "Erzstifft Salzburg") or after a place it qualifies: "Saalfelden,
  Salzburg", "Marktgemeinde St. Veit im Pongau, Salzburg", "St. Johann im Pongau
  (Salzburg)", "(Pinzgau, Salzburg)".
A qualifier counts also as adjective ("Wiener Secession"), unless the adjective
opens another known place name ("Wiener Neustadt").
Within one field value the most specific match wins: a match is dropped when
a finer match stands in the same value ("Wien I, Hofburg" keeps the Hofburg),
and a place after "bei" is dropped when another place precedes it ("Schloss
Laxenburg bei Wien"). A match becomes a statement with predicate `kp:place`,
origin `rule` (the rule claims the place; the authority supplies only the
coordinates), status `proposal`, `kp:verbatim` and `kp:span`; the gazetteer
never confirms.

LLM values (`llm_values`): the frozen answers of the P1+2 benchmark run of
LLM_MODEL (`pipeline/llm_bench.py`, cache `data/benchmark/cache/`) are replayed
for the sample's benchmark pool, offline; stage 5 sends no LLM request. S1
uses its standard pool. Other samples can name a frozen run and its pool
explicitly through `pipeline.run --llm-replay`. Only values that passed
the verbatim check become statements or spans: origin `llm-agent`, status
`proposal`, `kp:producer` `llm:<model>`, `kp:verbatim`, `kp:span`,
`kp:sourceField`, the model's `kp:concerns` and the run id. Whether the second
model produced the same value is counted in the report and gates nothing.
- Places, for records without a structured place with coordinates (the
  gazetteer's set): the statement's predicate is the model's role. Its object
  is the place the LLM name resolves to (`llm_place`): first a place of the
  sample with authority coordinates whose name is the LLM name or verbatim and
  names no other place, then the stage-4 cascade (`Reconciler.resolve`, lobid
  GND only, cached under `data/spacetime/cache/`, offline with `--offline`) on
  the name as a label; else a label entity without coordinates. Places the
  cascade adds are written to `extract/llm-entities.jsonl` without `kp:within`
  (deliberate shortcut: the hierarchy pass would materialise parents outside
  stage 4; upgrade: feed LLM labels into stage 4). Stage 7 decides placement:
  only a statement that concerns the object, or a depicted place of a depicted
  object, may place (`may_place`), and the coordinate is the authority's.
- Times, for records without a primary time span: a value whose verbatim
  `pipeline/timespan.py` parses gets its EDTF by that rule (the rule id stands
  in `kp:qualifiers`) and becomes a span of its role; a value of a role the
  contract does not know (acquisition, birth, death) is left out. The primary
  span is an object value of role creation, publication or collecting, in that
  order, then the narrowest, then the first in the text.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from pipeline._common import (
    canonical_json,
    display_path,
    read_jsonl,
    sample_out,
    sha256_text,
    slugify,
    write_json,
    write_jsonl,
)
from schema.producers import (
    PREDICATES,
    SOURCE_FIELDS,
    TIME_ROLES,
    field_text,
    origin_of,
)

GAZETTEER_GRANULARITIES = frozenset({"settlement", "district", "street", "building", "address"})
MIN_NAME_LENGTH = 4
# Place names that are also common German words or name parts and would match
# wrongly in titles and descriptions; collected from the S1/S2 matches
# (2026-11-30) and kept short on purpose, each entry a reviewed case.
STOPLIST = frozenset(
    {
        "Neubau", "Landstraße", "Wieden", "Mitte", "Ende", "Essen", "Halle", "Kirchen", "Haus", "Berg",
        "Bruck", "Feld", "Stein", "Baden", "Rain", "Eben", "Hall", "Gries", "Weiden", "Zell", "Moos",
        "Lauf", "Brand", "Kappel", "Mark", "Elend", "Bergen", "Mauer", "Graben", "Markt", "Neustadt",
        "Altstadt", "Innere Stadt", "Vorstadt", "Kloster", "Schloss", "Garten", "Stadt", "Land", "Insel",
    }
)  # fmt: skip
GAZETTEER_FIELDS = ("title", "description", "subject")
# Finest first; a match is dropped when a finer one stands in the same field value.
FINENESS = ("address", "building", "street", "district", "settlement")
BUILDING_RADIUS_KM = 15.0
# Land names that after "<place>, " or "<place> (" name the state, not the city.
LAND_NAMES = frozenset(
    {"Salzburg", "Tirol", "Kärnten", "Steiermark", "Vorarlberg", "Burgenland", "Niederösterreich", "Oberösterreich"}
)
# Names that are also common nouns: they match only with the context given here.
# "Münster" in "Freiburg im Breisgau, Münster und Mainz" is the minster (S2 agentic review).
CONDITIONAL_NAMES = {"Münster": re.compile(r"^\s*(?:\(\s*Westf|/\s*Westf|in Westf|i\.\s?W\.)")}
PORTRAIT = re.compile(r"\b(?:Porträt|Portrait|Bildnis|Brustbild)", re.IGNORECASE)
LIFE_EVENT = re.compile(
    r"\b(?:geb\.|geboren|gest\.|gestorb\.|gestorben|verst\.|verstorben)[^;()\n]{0,40}?\b(?:in|zu)\s+$"
)
TITLED_PERSON = re.compile(r"\b(?:Prof\.|Dr\.|Dir\.)\s[^,;()\n]{2,40},\s*$")
# An office held at a place names the person's seat, not the object's place:
# "Bischof Lupus von Regensburg", "Bürgermeister von Wien", "Lord Mayor of London".
# "in" is left out, because "Empfang Kaiser Franz Joseph I. in Wien" is the event's place.
OFFICE = re.compile(
    r"\b(?:Bischof|Erzbischof|Fürstbischof|Bürgermeister|Mayor|Präsident|Oberjurist|Rabbiner|Oberrabbiner|"
    r"Herzog|Herzogin|Graf|Gräfin|Abt)\b[^,;()\n]{0,30}?\s(?:von|of|zu)\s+$"
)
# A person named before "aus <Ort>": "H.Simon, aus Breslau" gives the person's origin.
NAMED_ORIGIN = re.compile(r"[A-ZÄÖÜ][\w.]+,\s*aus\s+$")
QUOTES = re.compile(r'„[^“”"\n]*[“”"]|“[^”\n]*”|»[^«\n]*«|«[^»\n]*»|"[^"\n]*"')
# Publisher and printer words make the following place an imprint, also after
# "in" ("Verlag Franz Schemm in Nürnberg", "Universal Edition in London").
PRINTER = re.compile(r"[Vv]erlag|\bDruck\b|\bDruckerei|[Bb]uchdruck|gedruckt|\bgedr\.|\bEdition\b|[Hh]erausgegeben")
# A territory word before a Land name makes it the state: "des Landes Salzburg",
# "des Hochen Erzstifft Salzburg", "Hochfürst: Salzburg".
TERRITORY = re.compile(r"\b(?:Land(?:es)?|Erzstif+t\w*|Hochstif+t\w*|Erzbistums?|Herzogtums?|Fürstentums?|Hochf\w*[.:]?)\s+$")
# A periodical before a place is an imprint, but "Zeitung ...: Der Brand in Wien"
# names what an illustration shows, so after "in", "zu" or "bei" the place stays.
PERIODICAL = re.compile(r"Society|Zeitung|Zeitschrift|Journal")
# Plate and edition numbers after a place mark a music imprint:
# "Josef Weinberger Leipzig (1897, Plattennummer 888)", "Universal Edition (London, nach 1952, UE 946 L W)".
PLATE_NUMBER = re.compile(r"(?:Platten|Verlags)-?(?:nummer|nr)|\bUE\s?\d", re.IGNORECASE)
# A bibliographic "<Ort> <Jahr>" closing a citation in a description: "Leipzig, 1905.",
# "Weinberger, Wien 1899.", "Leipzig und Winterthur 1778.", "München-Basel-Wien 1970",
# "Antwerpen 1576–1587.", "Wien 1911.Tafel 101", "Augsburg 1908, 1 Bd.". The year must
# close the clause, so "Wien 1945 und 1946" on a banknote and the title "Florenz 1598,
# anlässlich ..." (titles are not searched for this) stay.
IMPRINT_YEAR = re.compile(
    r"^(?:[-–][A-ZÄÖÜ][\w.]*)*(?:\s+(?:und|u\.)\s+[A-ZÄÖÜ][\w.]*)?,?\s+1[4-9]\d\d(?:\s?[-–/]\s?1?\d{2,3})?"
    r"(?:\s*(?:[.;|)\]]|$)|,\s*(?:\d|S\.|Bd\.|Nr\.|Kopf|Taf)|\.?Tafel)"
)
# A place inside or after the name of a holding or owning body; the word may end a
# compound ("Staatl. Kunstsammlungen Dresden", "Israelitischen Kultusgemeinde Wien").
HOLDING = re.compile(
    r"(?i:museums?|múzeum|muzéum|gallery|galerie|pinakothek|sammlung|sammlungen|schatzkammer|"
    r"domschatz|bibliothek|archiv|kultusgemeinde)\b[^,;()\n]{0,25}?(?:,\s*|\s+(?:in|zu|aus)\s+|\s+)$"
    r"|\bIKG\s+$"
)
PROVENANCE = re.compile(
    r"Geschenk|geschenkt|Spende|gestiftet|Nachlass|(?:an|ge)kauft|erworben|Auktion|Auction|übereignet|restituiert"
)
# A citation: "Amsterdam o. J.", or a year after the place where a page, number or
# volume follows or precedes ("Bd. 2, München 1624, S. 29"); an event "Florenz 1598" stays.
CITATION_AFTER = re.compile(r"^,?\s+(?:o\.\s?J\.|1[4-9]\d\d\b,?\s*(?:S\.|Nr\.|Seite|Bd\.|Taf))")
CITATION_BEFORE = re.compile(r"\b(?:Bd\.|Vol\.|Seite|Aufl\.|Nr\.)")
MUNICIPALITY = re.compile(r"(?:Markt|Stadt)?[Gg]emeinde\s+[^,;()\n]{1,40}?[,(]\s*$")
# Labels before a quote that is the object's own title or inscription.
OWN_TEXT_LABEL = re.compile(r"(?:Originaltitel|Titel|datiert|Aufschrift|Beschriftung|Inschrift)\s*:?\s*$")
WINDOW = 60
SAMPLE_SIZE = 100
CONTEXT = 60
QUALIFIED = re.compile(r"^(?P<base>.+?)\s+\((?P<qualifier>[^()]+)\)$")
BOILERPLATE = {
    "graz-museum": (
        "Leopold Bude dokumentierte in den letzten beiden Jahrzehnten des 19. Jahrhunderts "
        "fotografisch die Veränderungen im Grazer Stadtbild."
    ),
}


def boilerplate_end(text: str, provider_slug: str) -> int:
    """Offset where the record-specific text begins (0 without boilerplate)."""
    sentence = BOILERPLATE.get(provider_slug)
    if sentence and text.startswith(sentence):
        return len(sentence)
    return 0


def token_bounded_find(text: str, value: str, start: int) -> int:
    """First occurrence at or after start whose neighbours are not letters or
    digits, the same boundary `validate_statement` demands; -1 if none."""
    at = text.find(value, start)
    while at >= 0:
        end = at + len(value)
        if (at == 0 or not text[at - 1].isalnum()) and (end == len(text) or not text[end].isalnum()):
            return at
        at = text.find(value, at + 1)
    return -1


def parse_answer(raw: str) -> dict:
    """The JSON object in a model answer, with Markdown fences stripped."""
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip())
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("answer holds no JSON object")
    return json.loads(text[start : end + 1])


def placed_records(sample: str) -> tuple[set[str], set[str]]:
    """(records placed with coordinates in a non-current role, records with any non-current place)."""
    out = sample_out(sample)
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    placed, structured = set(), set()
    for row in read_jsonl(out / "mentions.jsonl"):
        for mention in row["mentions"]:
            if mention["predicate"] == "kp:currentPlace" or not mention["placeKey"]:
                continue
            resolved = resolution.get(mention["placeKey"]) or {}
            if not resolved.get("isPlace"):
                continue
            structured.add(row["id"])
            if resolved.get("hasGeo"):
                placed.add(row["id"])
    return placed, structured


def _km(a: dict, b: dict) -> float:
    """Great-circle distance in km between two schema:geo nodes."""
    lat1, lon1 = math.radians(a["schema:latitude"]), math.radians(a["schema:longitude"])
    lat2, lon2 = math.radians(b["schema:latitude"]), math.radians(b["schema:longitude"])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def building_qualifier(entity: dict, settlements: list[dict]) -> str | None:
    """Name of the nearest settlement within BUILDING_RADIUS_KM of a building, or None.

    Ties go to the name in sort order, so the result does not depend on file order.
    """
    near = [(round(_km(entity["schema:geo"], s["schema:geo"]), 3), s["schema:name"]) for s in settlements]
    near = [n for n in near if n[0] <= BUILDING_RADIUS_KM]
    return min(near)[1] if near else None


def gazetteer_names(sample: str) -> tuple[dict[str, tuple[str, str | None, str]], dict]:
    """Searchable name -> (place id, required qualifier, granularity), and what was left out."""
    out = sample_out(sample)
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    names: dict[str, set[tuple[str, str | None]]] = {}
    skipped: dict = {
        "coarseOrUnknownGranularity": 0,
        "tooShortOrLowercase": 0,
        "stoplist": set(),
        "ambiguous": [],
        "buildingWithoutSettlement": set(),
    }
    with_geo = [pid for pid, e in entities.items() if "schema:geo" in e]
    # Only places the sample's own labels resolved to: an enclosing place
    # materialised for kp:within ("Inner city") is no name the records use.
    resolved_ids = {r["placeId"] for r in resolution.values() if r.get("placeId")}
    usable = {
        pid for pid in with_geo if entities[pid].get("kp:granularity") in GAZETTEER_GRANULARITIES and pid in resolved_ids
    }
    settlements = [
        entities[pid]
        for pid in sorted(with_geo)
        if entities[pid].get("kp:granularity") == "settlement" and pid in resolved_ids
    ]

    def add(name: str, place_id: str) -> None:
        name = " ".join(name.split())
        qualifier = None
        if match := QUALIFIED.match(name):
            name, qualifier = match["base"], match["qualifier"]
        if len(name) < MIN_NAME_LENGTH or not name[:1].isupper():
            skipped["tooShortOrLowercase"] += 1
            return
        if name in STOPLIST:
            skipped["stoplist"].add(name)
            return
        entity = entities[place_id]
        if qualifier is None and entity.get("kp:granularity") == "building":
            # A building name is a homonym across cities ("Künstlerhaus" in Wien and
            # Salzburg); it counts only beside the settlement it stands in.
            qualifier = building_qualifier(entity, settlements)
            if qualifier is None or qualifier in name:
                if qualifier is None:
                    skipped["buildingWithoutSettlement"].add(name)
                    return
                qualifier = None  # "Künstlerhaus Wien" carries its settlement itself
        names.setdefault(name, set()).add((place_id, qualifier))

    skipped["coarseOrUnknownGranularity"] = len(with_geo) - len(usable)
    rows = [row for row in read_jsonl(out / "places.jsonl")
            if (resolution.get(row["key"]) or {}).get("placeId") in usable and not row["candidateOnly"]]  # fmt: skip
    # Stage 4 drops a qualifier that repeats the enclosing place from the display name
    # ("Herrengasse" within Graz); a label the records qualify keeps its qualifier here.
    qualified = {(resolution[row["key"]]["placeId"], m["base"]) for row in rows if (m := QUALIFIED.match(row["name"]))}
    for pid in sorted(usable):
        if (pid, entities[pid]["schema:name"]) not in qualified:
            add(entities[pid]["schema:name"], pid)
    for row in rows:
        add(row["name"], resolution[row["key"]]["placeId"])
    result = {}
    for name, targets in sorted(names.items()):
        places = sorted({pid for pid, _ in targets})
        if len(places) > 1:
            skipped["ambiguous"].append(name)
            continue
        qualifiers = {q for _, q in targets}
        # A name known both bare and qualified needs no qualifier.
        result[name] = (
            places[0],
            None if None in qualifiers else min(qualifiers),
            entities[places[0]]["kp:granularity"],
        )
    skipped["stoplist"] = sorted(skipped["stoplist"])
    skipped["buildingWithoutSettlement"] = sorted(skipped["buildingWithoutSettlement"])
    return result, skipped


def known_place_names(sample: str) -> frozenset[str]:
    """Every place name of the sample, resolved or not, for the `land-not-city` test."""
    out = sample_out(sample)
    found = {e["schema:name"] for e in read_jsonl(out / "entities.jsonl")}
    found |= {row["name"] for row in read_jsonl(out / "places.jsonl")}
    return frozenset(QUALIFIED.sub(r"\g<base>", n) for n in found)


def name_pattern(names: dict) -> re.Pattern | None:
    """One alternation, longest names first, bounded by non-alphanumeric characters
    (the boundary `validate_statement` checks)."""
    if not names:
        return None
    alternation = "|".join(re.escape(n) for n in sorted(names, key=lambda n: (-len(n), n)))
    return re.compile(rf"(?<![^\W_])(?:{alternation})(?![^\W_])")


def gazetteer_sample(sample: str, proposals: list[dict], size: int = SAMPLE_SIZE) -> list[dict]:
    """A deterministic sample of matches for a precision check: the first `size` records by sha256 of the id.

    Each row holds record id, provider, field, verbatim, the matched place and
    its name, and the field text 60 characters either side of the match.
    """
    out = sample_out(sample)
    by_record: dict[str, list[dict]] = {}
    for proposal in proposals:
        by_record.setdefault(proposal["recordId"], []).append(proposal)
    chosen = sorted(by_record, key=sha256_text)[:size]
    wanted = set(chosen)
    records = {r["id"]: r for r in read_jsonl(out / "records.jsonl") if r["id"] in wanted}
    names = {e["@id"]: e["schema:name"] for e in read_jsonl(out / "entities.jsonl")}
    rows = []
    for record_id in chosen:
        record = records[record_id]
        for match in by_record[record_id]:
            text = field_text(record[match["sourceField"]])
            begin, end = match["span"]
            rows.append(
                {
                    "recordId": record_id,
                    "provider": record["provider"],
                    "sourceField": match["sourceField"],
                    "verbatim": match["verbatim"],
                    "placeId": match["placeId"],
                    "placeName": names.get(match["placeId"]),
                    "context": text[max(0, begin - CONTEXT) : end + CONTEXT],
                    "span": match["span"],
                }
            )
    return rows


CONTEXT_PATTERNS = (
    PORTRAIT, LIFE_EVENT, TITLED_PERSON, OFFICE, NAMED_ORIGIN, QUOTES, PRINTER, PERIODICAL, PLATE_NUMBER,
    IMPRINT_YEAR, HOLDING, PROVENANCE, CITATION_AFTER, CITATION_BEFORE, OWN_TEXT_LABEL, MUNICIPALITY, TERRITORY,
    *CONDITIONAL_NAMES.values(),
)  # fmt: skip


def gazetteer_run(sample: str, names: dict) -> dict:
    """Run node of the deterministic gazetteer, identified by the hash of its names and settings."""
    settings = {
        "names": {name: list(target) for name, target in sorted(names.items())},
        "stoplist": sorted(STOPLIST),
        "minNameLength": MIN_NAME_LENGTH,
        "granularities": sorted(GAZETTEER_GRANULARITIES),
        # The context rules are part of the run's identity: a changed pattern is a new run.
        "contextRules": [p.pattern for p in CONTEXT_PATTERNS],
        "landNames": sorted(LAND_NAMES),
        "buildingRadiusKm": BUILDING_RADIUS_KM,
    }
    digest = sha256_text(canonical_json(settings))
    return {
        "@id": f"kp:run/{sample}-gazetteer-{digest[:12]}",
        "@type": "prov:Activity",
        "kp:producer": "rule:gazetteer-text",
        "kp:model": None,
        "kp:configSha256": digest,
        "prov:startedAtTime": None,
        "kp:cache": None,
    }


def _clause_before(text: str, begin: int, item_start: int, breaks: str = ";(/|") -> str:
    """Up to WINDOW characters before a match, cut at the last clause break of its field value.

    A closed bracket is no break ("Verlag von R Lechner (Wilh. Müller) Wien"), so
    brackets are masked before the break is searched.
    """
    before = text[max(item_start, begin - WINDOW) : begin]
    masked = re.sub(r"\([^()]*\)", lambda m: " " * len(m[0]), before)
    cut = max(masked.rfind(c) for c in breaks)
    return before[cut + 1 :] if cut >= 0 else before


def _quoted(text: str, begin: int, item_start: int, item_end: int) -> bool:
    """Whether the match lies inside a quoted work title of its field value.

    A quote that opens the value, follows "Originaltitel:", "datiert" or a
    similar label, or is followed by "(Originaltitel)" is the object's own
    title or inscription, which names what it shows, and does not count.
    """
    item = text[item_start:item_end]
    for quote in QUOTES.finditer(item):
        a, b = quote.start() + item_start, quote.end() + item_start
        if a < begin and b > begin:
            own = (
                not item[: quote.start()].strip()
                or OWN_TEXT_LABEL.search(item[: quote.start()])
                or re.match(r"\s*\(Originaltitel\)", item[quote.end() :])
            )
            return not own
    return False


def skip_reason(
    text: str, begin: int, end: int, name: str, field: str, known: frozenset[str] = frozenset()
) -> str | None:
    """Why a gazetteer match does not place the object, or None (reasons in the module docstring)."""
    item_start = text.rfind("\n", 0, begin) + 1
    item_end = text.find("\n", end)
    item_end = len(text) if item_end < 0 else item_end
    item = text[item_start:item_end]
    before, after = text[item_start:begin], text[end:item_end]
    clause = _clause_before(text, begin, item_start)
    if re.match(r"[\s-]*Umgebung\b", after):
        return "district-name"
    if before.endswith("-") and before[:-1][-1:].isalpha():
        return "compound-part"
    if name == "Wien" and before.endswith("an der "):
        return "theatre-an-der-wien"
    if name in CONDITIONAL_NAMES and not CONDITIONAL_NAMES[name].match(after):
        return "conditional-name"
    if (
        (re.search(r"\b(?:aus|von)\s+$", before) and PORTRAIT.search(item))
        or LIFE_EVENT.search(clause)
        or re.match(r"\s+(?:geboren|gestorben)\b", after)
        or TITLED_PERSON.search(clause)
        or OFFICE.search(clause)
        or NAMED_ORIGIN.search(before)
    ):
        return "person-origin"
    if _quoted(text, begin, item_start, item_end):
        return "quoted-title"
    sentence_start = not before.strip() or re.search(r"\.\s+$", before)
    # A printer's or publisher's word reaches over the "//" field separators of a
    # description ("Druck // Leopold Türkel, Wien"), so slashes do not cut its clause.
    wide = _clause_before(text, begin, item_start, ";(|")
    if (
        (field == "description" and sentence_start and re.match(r"\s?:\s", after))
        or PRINTER.search(wide)
        or (PERIODICAL.search(clause) and not re.search(r"\b(?:in|zu|bei)\s+$", before))
        or PLATE_NUMBER.search(re.split(r"[;|]", after, maxsplit=1)[0][:WINDOW])
        or (
            field == "description"
            and IMPRINT_YEAR.match(after)
            and not re.search(r"\b(?:in|im|zu|bei|aus|nach|von|vor|über|um)\s+$", before)
        )
        or (
            re.search(r"[,.]\s+$", before)
            and (CITATION_AFTER.match(after) or (CITATION_BEFORE.search(clause) and re.match(r",?\s+1[4-9]\d\d\b", after)))
        )
    ):
        return "imprint"
    if HOLDING.search(clause) or PROVENANCE.search(clause) or PROVENANCE.search(after[:WINDOW].split(".")[0]):
        return "provenance"
    if re.search(r"\bim\s+Stile?\s+(?:von|aus)\s+$", before):
        return "style-reference"
    if name in LAND_NAMES and _land_after_place(before, known):
        return "land-not-city"
    return None


def _land_after_place(before: str, known: frozenset[str]) -> bool:
    """Whether a Land name follows a place it qualifies, and so names the state.

    A territory word (TERRITORY); "Saalfelden, Salzburg" (a known place before the comma);
    "Marktgemeinde St. Veit im Pongau, Salzburg" (a municipality of any length);
    "(Pinzgau, Salzburg)" (inside a bracket after a place); "St. Johann im Pongau
    (Salzburg)" (a bracket after a capitalised word, the last of a multi-word name).
    """
    if TERRITORY.search(before):
        return True
    tail = before.rstrip()
    if not tail.endswith((",", "(")):
        return False
    words = re.sub(r"[(),.]", " ", tail).split()
    last = words[-1] if words else ""
    if tail.endswith("("):
        return last[:1].isupper()
    open_bracket = tail.rfind("(") > tail.rfind(")")
    return last in known or bool(MUNICIPALITY.search(before)) or (open_bracket and last[:1].isupper())


def qualifier_present(context: str, qualifier: str, known: frozenset[str] = frozenset()) -> bool:
    """Whether a record names the qualifier of a gazetteer name, as a word or as adjective.

    The adjective counts ("Wiener Secession", "Grazer Burg"), unless it opens the
    name of another place the sample knows: "Wiener Neustadt" does not name Wien.
    """
    if token_bounded_find(context, qualifier, 0) >= 0:
        return True
    adjective = qualifier + "er"
    at = token_bounded_find(context, adjective, 0)
    while at >= 0:
        following = re.match(r"\s+([A-ZÄÖÜ]\w*)", context[at + len(adjective) :])
        if not (following and f"{adjective} {following[1]}" in known):
            return True
        at = token_bounded_find(context, adjective, at + 1)
    return False


def _most_specific(found: list[dict], text_of: dict[str, str]) -> tuple[list[dict], int]:
    """Drop matches with a finer match, or an earlier match before "bei", in the same field value."""
    kept, dropped = [], 0
    by_item: dict[tuple[str, int], list[dict]] = {}
    for match in found:
        text = text_of[match["sourceField"]]
        by_item.setdefault((match["sourceField"], text.rfind("\n", 0, match["span"][0])), []).append(match)
    for matches in by_item.values():
        finest = min(FINENESS.index(m["granularity"]) for m in matches)
        first = min(m["span"][0] for m in matches)
        for match in matches:
            text = text_of[match["sourceField"]]
            near = re.search(r"\bbei\s+$", text[: match["span"][0]]) and match["span"][0] > first
            if FINENESS.index(match["granularity"]) > finest or near:
                dropped += 1
            else:
                kept.append(match)
    return kept, dropped


def gazetteer_match(
    record: dict,
    names: dict[str, tuple[str, str | None, str]],
    pattern: re.Pattern,
    known: frozenset[str] = frozenset(),
    skipped: Counter | None = None,
) -> list[dict]:
    """Token-bounded, exact-case matches of gazetteer names in title, description and subject.

    `skipped` counts the matches dropped by context (skip_reason) and by the
    most-specific rule.
    """
    skipped = Counter() if skipped is None else skipped
    context = "\n".join(
        [
            *record["title"],
            *record["description"],
            *record["spatial"],
            *record["subject"],
        ]
    )
    candidates, text_of = [], {}
    for field in GAZETTEER_FIELDS:
        text = text_of[field] = field_text(record[field])
        start = boilerplate_end(text, record["providerSlug"]) if field == "description" else 0
        # The holding institution's own name ("Volkskundemuseum Wien") names no place of the object.
        own = (
            [(m.start(), m.end()) for m in re.finditer(re.escape(record["provider"]), text)]
            if record["provider"]
            else []
        )
        for match in pattern.finditer(text, start):
            if any(b <= match.start() < e for b, e in own):
                continue
            name = match.group(0)
            place_id, qualifier, level = names[name]
            if qualifier and not qualifier_present(context, qualifier, known):
                continue
            if reason := skip_reason(text, match.start(), match.end(), name, field, known):
                skipped[reason] += 1
                continue
            candidates.append(
                {
                    "recordId": record["id"],
                    "placeId": place_id,
                    "verbatim": name,
                    "sourceField": field,
                    "span": [match.start(), match.end()],
                    "qualifier": qualifier,
                    "granularity": level,
                }
            )
    kept, dropped = _most_specific(candidates, text_of)
    skipped["less-specific"] += dropped
    found, seen = [], set()
    for match in kept:
        if match["placeId"] in seen:
            continue
        seen.add(match["placeId"])
        del match["granularity"]
        found.append(match)
    return found


# LLM values (module docstring)

# The default producing model of the benchmark (knowledge/benchmark.md, Models and settings).
LLM_MODEL = "deepseek-v4.1-flash"
LLM_PRODUCER = f"llm:{LLM_MODEL}"
# Samples whose benchmark run was made (knowledge/benchmark.md). The frozen answers are keyed by record,
# so a larger sample holding these records would replay them under a run that was never made.
LLM_SAMPLES = frozenset({"S1"})
PRIMARY_TIME_ROLES = ("creation", "publication", "collecting")
DATE_FIELDS = ("created", "issued", "date", "temporal")


def llm_runs(
    sample: str, cache: Path | None = None, replay: Path | None = None
) -> tuple[list[dict], dict[str, dict]]:
    """(benchmark pool rows, run per model) replayed from the frozen answers in cache; sends nothing."""
    from pipeline import llm_bench  # lazy: llm_bench imports this module

    if replay is not None:
        manifest = json.loads((replay / "run.json").read_text(encoding="utf-8"))
        manifest_sample = manifest["sample"]
        if manifest_sample != sample and not manifest_sample.startswith(f"{sample}-"):
            raise ValueError(
                f"{replay}: frozen run belongs to {manifest_sample}, expected {sample}"
            )
        canonical = {row["record"]: row for row in llm_bench.draw_sample(sample)}
        rows = list(read_jsonl(replay / "sample.jsonl"))
        if any(canonical.get(row["record"]) != row for row in rows):
            raise ValueError(
                f"{replay}: frozen sample rows differ from the current {sample} benchmark pool"
            )
        run = llm_bench.assemble_run(rows, LLM_MODEL, manifest_sample, replay / "cache")
        replay_fields = (
            "runId", "model", "promptSha256", "records", "missing", "perRecord", "items", "rejected"
        )
        if any(run[key] != manifest[key] for key in replay_fields):
            raise ValueError(f"{replay}: cached answers differ from the frozen run manifest")
        return rows, {LLM_MODEL: run}
    rows = llm_bench.draw_sample(sample)
    cache = llm_bench.BENCH / "cache" if cache is None else cache
    runs = {m: llm_bench.assemble_run(rows, m, sample, cache) for m in llm_bench.MODELS}
    return rows, runs


def llm_run_node(run: dict, replay: Path | None = None) -> dict:
    """Run node of a replayed LLM run; its id is the prompt version, model, sample and prompt hash."""
    return {
        "@id": f"kp:run/{run['runId']}",
        "@type": "prov:Activity",
        "kp:producer": f"llm:{run['model']}",
        "kp:model": run["model"],
        "kp:promptSha256": run["promptSha256"],
        "kp:temperature": run["setting"]["temperature"],
        "kp:seed": run["setting"]["seed"],
        "prov:startedAtTime": None,
        "kp:cache": (
            display_path(replay / "cache" / run["model"])
            if replay is not None
            else f"data/benchmark/cache/{run['model']}"
        ),
    }


def place_index(sample: str) -> dict[str, str]:
    """Name -> place id of the sample's places with authority coordinates; a name of several places is left out."""
    out = sample_out(sample)
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    names: dict[str, set[str]] = defaultdict(set)
    for pid, entity in entities.items():
        if "schema:geo" in entity:
            names[entity["schema:name"]].add(pid)
    for row in read_jsonl(out / "places.jsonl"):
        pid = (resolution.get(row["key"]) or {}).get("placeId")
        if pid in entities and "schema:geo" in entities[pid] and not row["candidateOnly"]:
            names[row["name"]].add(pid)
    return {name: next(iter(pids)) for name, pids in names.items() if len(pids) == 1}


def label_row(name: str, providers: Counter) -> dict:
    """A stage-2 place row for an LLM place name, so the stage-4 cascade can resolve it as a label."""
    return {
        "key": f"label:{slugify(name)}", "name": name, "reconcileLabel": name, "slug": slugify(name),
        "granularityGuess": None, "labels": {name: sum(providers.values())}, "mentions": sum(providers.values()),
        "candidateOnly": False, "byField": {}, "byPredicate": {}, "byProvider": dict(providers), "flags": {},
        "authorities": {"gnd": [], "geonames": [], "wikidata": []}, "institutionIds": [], "altLabels": [],
        "textStates": {}, "institutionCoordinates": None,
    }  # fmt: skip


def reconcile_labels(labels: dict[str, Counter], known: dict[str, dict], offline: bool,
                     fetcher=None) -> tuple[dict[str, str], dict[str, dict], dict]:  # fmt: skip
    """Resolve LLM place names with the stage-4 label cascade; (name -> place id, new entities, report).

    A name the cascade leaves unresolved gets no id. A resolved place the sample already holds keeps
    the sample's entity; a new one is returned without kp:within (module docstring).
    """
    from pipeline.reconcile import (  # lazy: only this pass needs the cascade
        Fetcher,
        Reconciler,
        _ordered,
    )

    fetcher = fetcher or Fetcher(offline=offline)
    reconciler = Reconciler(fetcher)
    resolved, reasons = {}, Counter()
    for name in sorted(labels):
        result = reconciler.resolve(label_row(name, labels[name]))
        if result.get("via"):
            resolved[name] = result["placeId"]
        reasons[result.get("via") or (result.get("reason") or "not-a-place").split(" (")[0]] += 1
    reconciler.assign_granularity()
    # A place the sample holds under another id (its GND record names the sample's Wikidata item, say)
    # is that entity: one place, one entity, or stage 6 joins the two by URI and stage 7 refuses it.
    by_uri = {_uri(same["@id"]): pid for pid, e in known.items() for same in e.get("schema:sameAs", [])}
    for name, pid in resolved.items():
        uris = [_uri(same["@id"]) for same in reconciler.entities[pid].get("schema:sameAs", [])]
        resolved[name] = next((by_uri[u] for u in uris if u in by_uri), pid)
    new = {pid: _ordered(reconciler.entities[pid]) for pid in sorted(set(resolved.values())) if pid not in known}
    report = {"labels": len(labels), "resolved": len(resolved), "byResult": dict(reasons.most_common()),
              "newEntities": len(new), "newWithGeo": sum(1 for e in new.values() if "schema:geo" in e),
              "http": dict(sorted(fetcher.stats.items())), "httpErrors": fetcher.errors}  # fmt: skip
    return resolved, new, report


def _uri(uri: str) -> str:
    return uri.rstrip("/")


def llm_places(items: list[dict], index: dict[str, str], resolved: dict[str, str]) -> list[dict]:
    """Statement rows of verbatim-checked LLM places, one per predicate, place, field and verbatim."""
    rows, seen = [], set()
    for item in items:
        name = item.get("name") or item["verbatim"]
        sample_place = index.get(name) or index.get(item["verbatim"])
        via = "sample-place" if sample_place else "label-cascade" if name in resolved else None
        place_id = sample_place or resolved.get(name) or f"kp:place/label-{slugify(name)}"
        key = (item["record"], item["role"], place_id, item["sourceField"], item["verbatim"])
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "recordId": item["record"], "predicate": item["role"], "placeId": place_id, "name": name,
            "verbatim": item["verbatim"], "sourceField": item["sourceField"], "span": item["span"],
            "concerns": item["concerns"], "run": item["run"], "producer": item["producer"],
            "via": via,
        })  # fmt: skip
    return rows


def llm_span(item: dict) -> dict:
    """The time span of a verbatim-checked LLM time value; begin, end and EDTF come from the date rule."""
    return {
        "kp:begin": item["begin"], "kp:end": item["end"], "kp:origin": origin_of(item["producer"]),
        "kp:sourceField": item["sourceField"], "kp:edtf": item["edtf"], "kp:original": item["verbatim"],
        "kp:producer": item["producer"], "kp:qualifiers": [item["edtfRule"]], "kp:timeRole": item["role"],
        "kp:concerns": item["concerns"], "kp:span": item["span"], "kp:run": item["run"],
    }  # fmt: skip


def llm_times(
    items: list[dict], spans_row: dict, withheld: frozenset[str] = frozenset()
) -> dict | None:
    """The LLM spans of a record without a primary span, the primary one first, or None when none is usable.

    Values the existing spans already quote (same field, verbatim inside kp:original) are left out.
    """
    if spans_row.get("creation"):
        return None
    existing = spans_row.get("spans") or []
    usable, seen = [], set()
    for item in items:
        key = (item["sourceField"], item["verbatim"], item["role"])
        if not item.get("edtf") or item["role"] not in TIME_ROLES or key in seen:
            continue
        if any(
            s["kp:sourceField"] == item["sourceField"] and item["verbatim"] in s.get("kp:original", "")
            for s in existing
        ):
            continue
        seen.add(key)
        usable.append(item)
    if not usable:
        return None
    eligible = [i for i in usable if i["concerns"] == "object" and i["role"] in PRIMARY_TIME_ROLES
                and i.get("itemId") not in withheld]  # fmt: skip
    primary = min(eligible, key=lambda i: (PRIMARY_TIME_ROLES.index(i["role"]), i["end"] - i["begin"],
                                           FIELD_ORDER.index(i["sourceField"]), i["span"][0]), default=None)  # fmt: skip
    ordered = ([primary] if primary else []) + [i for i in usable if i is not primary]
    return {"recordId": spans_row["id"], "primary": llm_span(primary) if primary else None,
            "spans": [llm_span(i) for i in ordered]}  # fmt: skip


# Date fields first: a date field states the object's date, a description may name any date.
FIELD_ORDER = (*DATE_FIELDS, "title", "description", "subject", "spatial", "coverage", "currentLocation")


def _withheld_items(replay: Path, items: list[dict]) -> list[dict]:
    review_path = replay / "review.json"
    reviews = (
        json.loads(review_path.read_text(encoding="utf-8"))
        if review_path.exists()
        else []
    )
    claim_ids = {item["itemId"] for item in items}
    withheld = {review["itemId"] for review in reviews}
    if (
        withheld - claim_ids
        or len(withheld) != len(reviews)
        or any(not review["reason"].strip() for review in reviews)
    ):
        raise ValueError(
            f"{review_path}: each withholding decision needs a unique known claim and a reason"
        )
    return reviews


def llm_values(
    sample: str,
    placed: set[str],
    offline: bool,
    fetcher=None,
    cache: Path | None = None,
    replay: Path | tuple[Path, ...] | None = None,
) -> dict:
    """Place and time rows, new entities, run nodes and report for frozen LLM values."""
    out = sample_out(sample)
    archives = (replay,) if isinstance(replay, Path) else (replay or (None,))
    rows, model_runs, reviews = [], [], []
    seen_records, seen_runs = set(), set()
    for archive in archives:
        part, runs = llm_runs(sample, cache, archive)
        run = runs[LLM_MODEL]
        records = {row["record"] for row in part}
        if (
            len(records) != len(part)
            or records & seen_records
            or run["runId"] in seen_runs
        ):
            raise ValueError(f"{archive}: frozen run or record appears more than once")
        seen_records.update(records)
        seen_runs.add(run["runId"])
        rows.extend(part)
        model_runs.append((run, archive))
        if archive is not None:
            reviews.extend(_withheld_items(archive, run["items"]))
    items = [item for run, _ in model_runs for item in run["items"]]
    rejected = [item for run, _ in model_runs for item in run["rejected"]]
    withheld = frozenset(review["itemId"] for review in reviews)
    withheld_time = [
        review
        for review in reviews
        if any(
            item["itemId"] == review["itemId"] and item["kind"] == "time"
            for item in items
        )
    ]
    others = {(i["record"], i["kind"], i["sourceField"], i["verbatim"]) for m, r in runs.items() if m != LLM_MODEL
              for i in r["items"]}  # fmt: skip
    places = [i for i in items if i["kind"] == "place" and i["record"] not in placed and i["itemId"] not in withheld
              and i["sourceField"] in SOURCE_FIELDS and i["role"] in PREDICATES]  # fmt: skip
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    index = place_index(sample)
    providers = {r["record"]: r["provider"] for r in rows}
    labels: dict[str, Counter] = defaultdict(Counter)
    for item in places:
        name = item.get("name") or item["verbatim"]
        if name not in index and item["verbatim"] not in index:
            labels[name][providers[item["record"]]] += 1
    resolved, new, cascade = (
        reconcile_labels(labels, entities, offline, fetcher) if labels else ({}, {}, {})
    )
    place_rows = llm_places(places, index, resolved)
    known = {**entities, **new}
    for row in place_rows:
        if row["placeId"] not in known:
            new[row["placeId"]] = {"@id": row["placeId"], "@type": "schema:Place", "schema:name": row["name"],
                                   "schema:sameAs": [], "kp:humanVerified": False}  # fmt: skip
            known[row["placeId"]] = new[row["placeId"]]
        row["hasGeo"] = "schema:geo" in known[row["placeId"]]
    times_by_record: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        if item["kind"] == "time" and item["sourceField"] in FIELD_ORDER:
            times_by_record[item["record"]].append(item)
    time_rows = []
    for spans_row in read_jsonl(out / "timespans.jsonl"):
        if spans_row["id"] in times_by_record and (
            found := llm_times(times_by_record[spans_row["id"]], spans_row, withheld)
        ):
            time_rows.append(found)
    placing = [r for r in place_rows if r["hasGeo"] and r["predicate"] != "kp:currentPlace"
               and (r["concerns"] == "object" or (r["concerns"] == "depicted_object" and r["predicate"] == "kp:depictedPlace"))]  # fmt: skip
    report = {
        "run": (f"kp:run/{model_runs[0][0]['runId']}" if len(model_runs) == 1 else None), "model": LLM_MODEL, "poolRecords": len(rows),
        "recordsAnswered": sum(run["records"] - len(run["missing"]) for run, _ in model_runs), "itemsVerbatimOk": len(items),
        "rejected": dict(Counter(r["reason"] for r in rejected).most_common()),
        "placeStatements": len(place_rows), "placeStatementsByVia": dict(Counter(r["via"] or "label" for r in place_rows)),
        "placeStatementsWithGeo": sum(r["hasGeo"] for r in place_rows),
        "recordsWithPlacingCandidate": len({r["recordId"] for r in placing}),
        "recordsWithTimeSpans": len(time_rows),
        "recordsWithPrimaryTimeSpan": sum(1 for r in time_rows if r["primary"]),
        "secondModelSameValue": {"places": sum((r["recordId"], "place", r["sourceField"], r["verbatim"]) in others for r in place_rows),
                                 "timeSpans": sum((t["recordId"], "time", s["kp:sourceField"], s["kp:original"]) in others
                                                  for t in time_rows for s in t["spans"])},
        "labelCascade": cascade,
    }  # fmt: skip
    if len(runs) == 1:
        report["secondModelSameValue"] = None
    if withheld_time:
        report["withheldFromPrimaryTime"] = withheld_time
    if any(review not in withheld_time for review in reviews):
        report["withheldPlaces"] = [
            review for review in reviews if review not in withheld_time
        ]
    if len(model_runs) > 1:
        report["runs"] = [f"kp:run/{run['runId']}" for run, _ in model_runs]
    nodes = [
        llm_run_node(run, archive)
        for run, archive in model_runs
        if archive is not None or place_rows or time_rows
    ]
    return {
        "places": place_rows,
        "times": time_rows,
        "entities": list(new.values()),
        "runs": nodes,
        "report": report,
    }


NO_LLM = {"places": [], "times": [], "entities": [], "runs": [], "report": {"note": "no benchmark run for this sample"}}


def run(
    sample: str,
    offline: bool = False,
    llm_cache: Path | None = None,
    fetcher=None,
    llm_replay: Path | tuple[Path, ...] | None = None,
) -> dict:
    """Gazetteer, then the frozen LLM values, for a sample.

    `llm_cache` (default data/benchmark/cache/) and `fetcher` (the label cascade's authority
    fetcher) let tests replace the frozen answers and lookups.
    """
    out = sample_out(sample)
    extract_out = out / "extract"
    placed, structured = placed_records(sample)
    llm = (
        llm_values(sample, placed, offline, fetcher, llm_cache, llm_replay)
        if llm_replay is not None or sample in LLM_SAMPLES
        else NO_LLM
    )
    names, skipped = gazetteer_names(sample)
    known = known_place_names(sample)
    pattern = name_pattern(names)
    dropped: Counter = Counter()
    proposals, gained, candidates = [], set(), 0
    for record in read_jsonl(out / "records.jsonl"):
        if record["id"] in placed:
            continue
        candidates += 1
        matches = gazetteer_match(record, names, pattern, known, dropped) if pattern else []
        proposals.extend(matches)
        if matches:
            gained.add(record["id"])
    run_node = gazetteer_run(sample, names)
    for proposal in proposals:
        proposal["run"] = run_node["@id"]
    write_jsonl(out / "gazetteer.jsonl", proposals)
    write_jsonl(out / "gazetteer-sample.jsonl", gazetteer_sample(sample, proposals))
    write_jsonl(extract_out / "llm.jsonl", llm["places"])
    write_jsonl(extract_out / "llm-times.jsonl", llm["times"])
    write_jsonl(extract_out / "llm-entities.jsonl", llm["entities"])
    runs = [run_node, *llm["runs"]]
    reconcile_run = out / "reconcile-run.json"
    if reconcile_run.exists():
        runs.insert(0, json.loads(reconcile_run.read_text(encoding="utf-8")))
    write_jsonl(out / "runs.jsonl", runs)
    report = {
        "sample": sample,
        "gazetteer": {
            "run": run_node["@id"],
            "names": len(names),
            "namesWithQualifier": sum(1 for _, q, _ in names.values() if q),
            "matchesDropped": dict(sorted(dropped.items())),
            "skipped": skipped,
            "recordsNotPlaced": candidates,
            "recordsNotPlacedWithoutStructuredPlace": candidates - len(structured - placed),
            "proposals": len(proposals),
            "recordsGained": len(gained),
            "recordsGainedWithoutStructuredPlace": len(gained - structured),
            "proposalsByField": dict(Counter(p["sourceField"] for p in proposals).most_common()),
            "sample": display_path(out / "gazetteer-sample.jsonl"),
        },
        "llm": llm["report"],
    }
    write_json(out / "extract-report.json", report)
    return report
