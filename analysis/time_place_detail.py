# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Profile the details that decide how dates and places are normalised (lane DATA-03).

Reads the export form of a sample stage (data/samples/<stage>, see analysis/eda.py) and, for item 1, Kulturpool's
derived dateMin from the search documents in data/open/. Writes data/analysis/detail_<stage>.json and .md.

Items, each per provider with counts and real examples:
1. date-field conflicts: records where two of created, date, temporal and issued carry years whose intervals do
   not overlap, classed by the gap between them;
2. roles inside date strings: "Entwurf: 1817" prefixes and parenthesised notes such as "(Skizzenbuch: 1927-1928)"
   or "(Erstausgabe 1526)", counted by role term;
3. dates in the description finer than the date field: a day, a month or a season with a year in the description
   while the date fields give a year or a span, split into "inside the field span" (a refinement) and "outside"
   (a conflict);
4. place-label cleaning: role prefixes, cataloguer brackets, question marks, comma hierarchies, historical names
   and language variants, and how many distinct labels remain after cleaning;
5. records without a place field whose title or subject names a place of the holding's own place vocabulary.

Design decisions:
- Reuses the value readers and classifiers of analysis/eda.py, so both scripts read places and dates the same way.
- The gazetteer for item 5 is built from the cleaned place labels of the holding itself (labels that occur at
  least GAZETTEER_MIN times and are not placeholders or dates) and matched on whole word n-grams of title and
  subject. It measures how far the institutions' own vocabulary reaches into the text; a name outside it is not
  found, so the counts are a lower bound for what an authority gazetteer or an LLM would find.
- Historical names and language variants come from short hand-made lists (HISTORICAL, EXONYMS); their counts are
  lower bounds as well.

Script pipeline regime (imports analysis/eda.py). Usage:
    python analysis/time_place_detail.py [--stage S3] [--samples data/samples] [--open-dir data/open]
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eda

DATE_FIELDS = ("created", "date", "temporal", "issued")
# four-digit years only: three-digit numbers in date fields are mostly issue or volume numbers ("1809,118")
YEAR = re.compile(r"(?<![\d,])(1\d{3}|20[0-2]\d)(?!\d)")
MONTHS = "Jänner|Januar|Jan\\.|Februar|Feber|Feb\\.|März|April|Mai|Juni|Juli|August|Aug\\.|September|Sept?\\.|Oktober|Okt\\.|November|Nov\\.|Dezember|Dez\\."
DESC_DATE = (
    ("day", re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(1\d{3}|20[0-2]\d)\b")),
    ("day", re.compile(rf"\b\d{{1,2}}\.\s*(?:{MONTHS})\s*(1\d{{3}}|20[0-2]\d)\b")),
    ("month", re.compile(rf"\b(?:{MONTHS})\s*(1\d{{3}}|20[0-2]\d)\b")),
    (
        "season",
        re.compile(
            r"\b(?:Frühjahr|Frühling|Sommer|Herbst|Winter|Anfang|Mitte|Ende)\s+(?:des\s+Jahres\s+)?(1\d{3}|20[0-2]\d)\b"
        ),
    ),
)
# role terms inside date strings: "Entwurf: 1817", "1928 (Skizzenbuch: 1927-1928)", "1796 (Erstausgabe 1526)"
PAREN_NOTE = re.compile(r"\(([^()\d:]{3,40})[:,]?[^()]*\)")
HISTORICAL = {
    "Pressburg": "Bratislava",
    "Lemberg": "Lviv",
    "Czernowitz": "Chernivtsi",
    "Czernowitza": "Chernivtsi",
    "Agram": "Zagreb",
    "Laibach": "Ljubljana",
    "Konstantinopel": "Istanbul",
    "Königsberg": "Kaliningrad",
    "Breslau": "Wrocław",
    "Brünn": "Brno",
    "Olmütz": "Olomouc",
    "Ofen": "Buda",
    "Temesvar": "Timișoara",
    "Temeswar": "Timișoara",
    "Reichenberg": "Liberec",
    "Karlsbad": "Karlovy Vary",
    "Marienbad": "Mariánské Lázně",
    "Pilsen": "Plzeň",
    "Danzig": "Gdańsk",
    "Stettin": "Szczecin",
    "Kronstadt": "Brașov",
    "Hermannstadt": "Sibiu",
    "Fiume": "Rijeka",
    "Abbazia": "Opatija",
    "Pola": "Pula",
    "Görz": "Gorizia",
    "Marburg an der Drau": "Maribor",
    "Cilli": "Celje",
    "Pettau": "Ptuj",
    "Troppau": "Opava",
    "Teschen": "Cieszyn",
    "Iglau": "Jihlava",
    "Znaim": "Znojmo",
    "Budweis": "České Budějovice",
    "Leitmeritz": "Litoměřice",
    "Aussig": "Ústí nad Labem",
    "Ödenburg": "Sopron",
    "Raab": "Győr",
    "Großwardein": "Oradea",
    "Klausenburg": "Cluj-Napoca",
    "Tiflis": "Tbilisi",
    "St. Petersburg": "Sankt Petersburg",
    "Petersburg": "Sankt Petersburg",
    "Leningrad": "Sankt Petersburg",
    "Batavia": "Jakarta",
    "Smyrna": "İzmir",
    "Ragusa": "Dubrovnik",
    "Spalato": "Split",
    "Zara": "Zadar",
}
EXONYMS = {
    "Wien": ("Vienna", "Vienne", "Wenen"),
    "Prag": ("Praha", "Prague", "Praga"),
    "München": ("Munich", "Monaco di Baviera"),
    "Venedig": ("Venezia", "Venice", "Venise"),
    "Rom": ("Roma", "Rome"),
    "Mailand": ("Milano", "Milan"),
    "Florenz": ("Firenze", "Florence"),
    "Neapel": ("Napoli", "Naples"),
    "Krakau": ("Kraków", "Krakow", "Cracow"),
    "Warschau": ("Warszawa", "Warsaw"),
    "Budapest": ("Buda-Pest",),
    "Köln": ("Cologne", "Koeln"),
    "Nürnberg": ("Nuremberg", "Nuernberg"),
    "Brüssel": ("Bruxelles", "Brussels"),
    "Antwerpen": ("Anvers", "Antwerp"),
    "Genf": ("Genève", "Geneva"),
    "Triest": ("Trieste",),
    "Moskau": ("Moskva", "Moscow"),
    "Kopenhagen": ("København", "Copenhagen"),
    "London": ("Londres",),
    "Paris": (),
}
GAZETTEER_MIN = 3
# capitalised German words that are also place labels somewhere in the holding and would flood item 5
GAZETTEER_STOP = frozenset(
    [
        "Brief",
        "Haus",
        "Kirche",
        "Schloss",
        "Burg",
        "Stadt",
        "Markt",
        "Dorf",
        "Platz",
        "Straße",
        "Gasse",
        "Berg",
        "Tal",
        "See",
        "Hof",
        "Garten",
        "Park",
        "Museum",
        "Galerie",
        "Mai",
        "Juni",
        "Juli",
        "August",
        "Kreuz",
        "Maria",
        "Neu",
        "Alt",
        "Ost",
        "West",
        "Nord",
        "Süd",
        "Land",
        "Insel",
        "Bad",
        "Bach",
        "Wald",
        "Feld",
        "Mühle",
        "Turm",
        "Tor",
        "Brücke",
        "Bild",
        "Ansicht",
        "Porträt",
        "Portrait",
        "Blatt",
        "Karte",
        "Plan",
        "Titel",
        "Teil",
        "Band",
        "Heft",
        "Nr",
        "Blick",
        "Erde",
        "Secession",
        "Sonne",
        "Mond",
    ]
)


def years_of(text: str) -> list[int]:
    return [
        int(y) for y in YEAR.findall(eda.split_date_role(text)[1]) if int(y) <= 2030
    ]


def field_interval(cho: dict, field: str) -> tuple[int, int] | None:
    ys = [
        y for label, _ in eda.values_of(cho.get(field) or []) for y in years_of(label)
    ]
    return (min(ys), max(ys)) if ys else None


def gap_class(a: tuple[int, int], b: tuple[int, int]) -> str:
    gap = max(a[0], b[0]) - min(a[1], b[1])
    if gap <= 0:
        return "overlap"
    if gap <= 10:
        return "gap 1-10 y"
    return "gap 11-50 y" if gap <= 50 else "gap >50 y"


def clean_label(label: str) -> tuple[str, list[str]]:
    """Strip role prefix, brackets and question marks; return the cleaned label and the operations applied."""
    ops = []
    text = label.strip()
    if m := eda.ROLE_PREFIX.match(text):
        ops.append("role prefix")
        text = m.group(2).strip()
    if "[" in text or "]" in text:
        ops.append("cataloguer brackets")
        text = text.replace("[", "").replace("]", "").strip()
    if "?" in text:
        ops.append("question mark")
        text = text.replace("?", "").strip()
    if "," in text:
        ops.append("comma hierarchy")
    return re.sub(r"\s+", " ", text), ops


def hierarchy_shape(text: str) -> str:
    """Name the shape of a comma-separated label by the granularity of its first and last part."""
    parts = [p.strip() for p in text.split(",") if p.strip()]
    first, last = eda.classify_place(parts[0])[0], eda.classify_place(parts[-1])[0]
    if first == "settlement" and last in ("building", "street", "address", "district"):
        return "settlement, then finer part"
    if last in ("country", "region") or (len(parts) >= 3):
        return "place, then region or country"
    return f"{first}, {last}"


def ngrams(text: str, n_max: int = 3) -> set[str]:
    words = re.findall(
        r"[A-ZÄÖÜ][\wäöüß.\-]*(?:\s+(?:an der|am|im|bei|in der|ob der)\s+[A-ZÄÖÜ][\wäöüß\-]*)?|[\wäöüß\-]+",
        text,
    )
    out = set()
    for n in range(1, n_max + 1):
        for i in range(len(words) - n + 1):
            out.add(" ".join(words[i : i + n]))
    return out


class Detail:
    def __init__(self, spans: dict[str, tuple[int, int]]) -> None:
        self.spans = spans
        self.records: Counter = Counter()
        self.multi_field: Counter = Counter()
        self.conflict: dict[str, Counter] = defaultdict(Counter)
        self.conflict_pairs: dict[str, Counter] = defaultdict(Counter)
        self.conflict_examples: dict[str, list] = defaultdict(list)
        self.datemin_outside: Counter = Counter()
        self.roles: dict[str, Counter] = defaultdict(Counter)
        self.role_examples: dict[str, list] = defaultdict(list)
        self.multi_role_values: Counter = Counter()
        self.desc: dict[str, Counter] = defaultdict(Counter)
        self.desc_examples: dict[str, list] = defaultdict(list)
        self.labels: Counter = Counter()
        self.label_provider: dict[str, set] = defaultdict(set)
        self.entity_languages: Counter = Counter()
        self.bilingual_records: Counter = Counter()
        self.no_place: Counter = Counter()
        self.text_hits: dict[str, Counter] = defaultdict(Counter)
        self.hit_examples: dict[str, list] = defaultdict(list)
        self.pending: list[
            tuple[str, str, str, str]
        ] = []  # provider, kp_id, title, subjects of records without place

    def add(self, line: dict) -> None:
        agg = line["content"]
        cho = agg.get("aggregatedCHO") or {}
        provider = eda.plain(agg.get("dataProvider")) or "unknown"
        title = eda.plain(cho.get("title"))
        self.records[provider] += 1
        intervals = self._conflicts(provider, cho, title, line["kp_id"])
        self._roles(provider, cho, title)
        self._description(provider, cho, intervals, title)
        self._places(provider, cho, title, line["kp_id"])

    def _conflicts(
        self, provider: str, cho: dict, title: str, kp_id: str
    ) -> dict[str, tuple[int, int]]:
        intervals = {f: iv for f in DATE_FIELDS if (iv := field_interval(cho, f))}
        if len(intervals) >= 2:
            self.multi_field[provider] += 1
            worst = "overlap"
            order = ("overlap", "gap 1-10 y", "gap 11-50 y", "gap >50 y")
            for a in intervals:
                for b in intervals:
                    if a < b:
                        cls = gap_class(intervals[a], intervals[b])
                        if cls != "overlap":
                            self.conflict_pairs[provider][f"{a}/{b}"] += 1
                        worst = max(worst, cls, key=order.index)
            self.conflict[provider][worst] += 1
            if worst != "overlap" and len(self.conflict_examples[provider]) < 4:
                self.conflict_examples[provider].append(
                    {
                        "title": title[:80],
                        **{
                            f: [lab for lab, _ in eda.values_of(cho.get(f) or [])][:3]
                            for f in intervals
                        },
                    }
                )
        if intervals and kp_id in self.spans:
            lo_year = eda.civil_year(self.spans[kp_id][0])
            lo = min(iv[0] for iv in intervals.values())
            hi = max(iv[1] for iv in intervals.values())
            self.datemin_outside[(provider, not (lo <= lo_year <= hi))] += 1
        return intervals

    def _roles(self, provider: str, cho: dict, title: str) -> None:
        for field in DATE_FIELDS:
            for label, _ in eda.values_of(cho.get(field) or []):
                terms = []
                # some Akademie values hold two roles on two lines ("Aufnahme: 1881 - 1919\nOriginal: um 1650")
                lines = [ln for ln in label.splitlines() if ln.strip()]
                if len(lines) > 1:
                    self.multi_role_values[provider] += 1
                for ln in lines:
                    if role := eda.split_date_role(ln)[0]:
                        terms.append(role.strip("( ").lower())
                terms += [
                    m.group(1).strip().lower() for m in PAREN_NOTE.finditer(label)
                ]
                for term in terms:
                    self.roles[provider][term] += 1
                    key = f"{provider}|{term}"
                    if len(self.role_examples[key]) < 3:
                        self.role_examples[key].append(label[:90])

    def _description(
        self, provider: str, cho: dict, intervals: dict, title: str
    ) -> None:
        text = " ".join(lab for lab, _ in eda.values_of(cho.get("description") or []))
        if not text:
            return
        found = []
        for kind, rx in DESC_DATE:
            for m in rx.finditer(text):
                found.append((kind, int(m.group(m.lastindex)), m.group(0)))
        if not found:
            return
        if not intervals:
            self.desc[provider]["finer date, no date field"] += 1
            return
        lo = min(iv[0] for iv in intervals.values())
        hi = max(iv[1] for iv in intervals.values())
        inside = [f for f in found if lo <= f[1] <= hi]
        key = "inside the field span" if inside else "outside the field span"
        self.desc[provider][key] += 1
        if len(self.desc_examples[f"{provider}|{key}"]) < 3:
            sample = (inside or found)[0][2]
            pos = text.find(sample)
            self.desc_examples[f"{provider}|{key}"].append(
                {
                    "field": {
                        f: [lab for lab, _ in eda.values_of(cho.get(f) or [])][:2]
                        for f in intervals
                    },
                    "description": text[max(0, pos - 60) : pos + 60],
                }
            )

    def _places(self, provider: str, cho: dict, title: str, kp_id: str) -> None:
        has_place = False
        de_en = set()
        for prop in ("spatial", "coverage"):
            for label, entity in eda.values_of(cho.get(prop) or []):
                if entity is not None:
                    if entity.get("type") == "TimeSpan":
                        continue
                    langs = {
                        lab.get("@language")
                        for lab in (entity.get("prefLabel") or [])
                        if isinstance(lab, dict)
                    }
                    if len(langs) > 1:
                        self.entity_languages[provider] += 1
                if (
                    prop == "coverage"
                    and eda.classify_date(label) in eda.COVERAGE_DATES
                ):
                    continue
                if not label or eda.classify_place(label)[0] == "placeholder":
                    continue
                has_place = True
                self.labels[label] += 1
                self.label_provider[label].add(provider)
                if m := eda.ROLE_PREFIX.match(label):
                    de_en.add(m.group(2).strip())
        if len(de_en) and any(
            eda.ROLE_PREFIX.match(lab)
            and lab.split(":")[0] in ("depicted site", "place of manufacture")
            for lab, _ in eda.values_of(cho.get("spatial") or [])
        ):
            self.bilingual_records[provider] += 1
        if not has_place:
            self.no_place[provider] += 1
            subjects = " | ".join(
                lab for lab, _ in eda.values_of(cho.get("subject") or [])
            )
            self.pending.append((provider, kp_id, title, subjects))

    def match_text(self) -> dict:
        """Item 5: look up title and subject n-grams of records without a place in the holding's own place labels."""
        gazetteer = {}
        for label, n in self.labels.items():
            cleaned, _ = clean_label(label)
            head = cleaned.split(",")[0].strip()
            if (
                n < GAZETTEER_MIN
                or len(head) < 4
                or head in GAZETTEER_STOP
                or not head[0].isupper()
            ):
                continue
            if eda.classify_place(head)[0] in ("placeholder", "date in place field"):
                continue
            gazetteer[head] = gazetteer.get(head, 0) + n
        for provider, _kp_id, title, subjects in self.pending:
            in_title = sorted(g for g in ngrams(title) if g in gazetteer)
            in_subject = sorted(g for g in ngrams(subjects) if g in gazetteer)
            key = (
                "title and subject"
                if in_title and in_subject
                else "title"
                if in_title
                else "subject"
                if in_subject
                else "none"
            )
            self.text_hits[provider][key] += 1
            if key != "none" and len(self.hit_examples[provider]) < 4:
                self.hit_examples[provider].append(
                    {
                        "title": title[:90],
                        "subject": subjects[:90],
                        "match": (in_title or in_subject)[:3],
                    }
                )
        self.pending = []
        return {
            "gazetteer_size": len(gazetteer),
            "gazetteer_top": Counter(gazetteer).most_common(25),
        }

    def cleaning(self) -> dict:
        ops: Counter = Counter()
        ops_values: Counter = Counter()
        examples: dict[str, list] = defaultdict(list)
        shapes: Counter = Counter()
        shape_examples: dict[str, list] = defaultdict(list)
        cleaned_keys = set()
        historical: Counter = Counter()
        hist_examples: dict[str, list] = defaultdict(list)
        variants: dict[str, Counter] = defaultdict(Counter)
        for label, n in self.labels.items():
            cleaned, applied = clean_label(label)
            key = cleaned.lower()
            cleaned_keys.add(key)
            for op in applied:
                ops[op] += 1
                ops_values[op] += n
                if len(examples[op]) < 6:
                    examples[op].append(label)
            if "comma hierarchy" in applied:
                shape = hierarchy_shape(cleaned)
                shapes[shape] += n
                if len(shape_examples[shape]) < 5:
                    shape_examples[shape].append(cleaned)
            for part in (p.strip() for p in cleaned.split(",")):
                if part in HISTORICAL:
                    historical[part] += n
                    if len(hist_examples[part]) < 2:
                        hist_examples[part].append(label)
                for german, others in EXONYMS.items():
                    if part == german or part in others:
                        variants[german][part] += n
        return {
            "distinct_labels": len(self.labels),
            "distinct_after_cleaning": len(cleaned_keys),
            "operations_distinct": dict(ops),
            "operations_values": dict(ops_values),
            "operation_examples": dict(examples),
            "hierarchy_shapes": dict(shapes),
            "hierarchy_examples": dict(shape_examples),
            "historical": dict(historical.most_common()),
            "historical_examples": dict(hist_examples),
            "historical_modern": {k: HISTORICAL[k] for k in historical},
            "exonym_variants": {k: dict(v) for k, v in variants.items() if len(v) > 1},
            "entities_with_multilingual_labels": dict(self.entity_languages),
            "akademie_bilingual_records": dict(self.bilingual_records),
        }


def summarise(d: Detail) -> dict:
    providers = [p for p, _ in d.records.most_common()]
    text = d.match_text()
    return {
        "records": dict(d.records),
        "providers": providers,
        "conflicts": {
            p: {"records_with_2_fields": d.multi_field[p], **dict(d.conflict[p])}
            for p in providers
            if d.multi_field[p]
        },
        "conflict_pairs": {
            p: dict(d.conflict_pairs[p]) for p in providers if d.conflict_pairs[p]
        },
        "conflict_examples": {
            p: d.conflict_examples[p] for p in providers if d.conflict_examples[p]
        },
        "datemin_outside_field_years": {
            p: d.datemin_outside[(p, True)]
            for p in providers
            if d.datemin_outside[(p, True)]
        },
        "datemin_compared": {
            p: d.datemin_outside[(p, True)] + d.datemin_outside[(p, False)]
            for p in providers
        },
        "roles": {p: dict(d.roles[p].most_common(15)) for p in providers if d.roles[p]},
        "role_examples": dict(d.role_examples),
        "multi_line_date_values": dict(d.multi_role_values),
        "description_dates": {p: dict(d.desc[p]) for p in providers if d.desc[p]},
        "description_examples": dict(d.desc_examples),
        "place_cleaning": d.cleaning(),
        "no_place": dict(d.no_place),
        "text_places": {p: dict(d.text_hits[p]) for p in providers if d.text_hits[p]},
        "text_place_examples": {
            p: d.hit_examples[p] for p in providers if d.hit_examples[p]
        },
        **text,
    }


def render_markdown(s: dict, stage: str, generated: str) -> str:
    rec = s["records"]
    lines = [
        f"# Time and place detail of {stage}, generated {generated}",
        "",
        f"Produced by `analysis/time_place_detail.py --stage {stage}`.",
        "",
    ]
    lines += [
        "## 1 Date-field conflicts",
        "",
        "| Provider | records with 2+ date fields | overlap | gap 1-10 y | gap 11-50 y | gap >50 y | conflicting pairs | dateMin outside the field years |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for p, c in s["conflicts"].items():
        pairs = "; ".join(f"{k} {v}" for k, v in s["conflict_pairs"].get(p, {}).items())
        lines.append(
            f"| {p} | {c['records_with_2_fields']} | {c.get('overlap', 0)} | {c.get('gap 1-10 y', 0)} | {c.get('gap 11-50 y', 0)} | {c.get('gap >50 y', 0)} | {pairs} | {s['datemin_outside_field_years'].get(p, 0)} of {s['datemin_compared'].get(p, 0)} |"
        )
    lines += ["", "Examples:", ""]
    for p, exs in s["conflict_examples"].items():
        for ex in exs[:2]:
            lines.append(f"- {p}: {json.dumps(ex, ensure_ascii=False)}")
    lines += [
        "",
        "## 2 Roles inside date strings",
        "",
        "| Provider | role terms (values) |",
        "|---|---|",
    ]
    for p, r in s["roles"].items():
        lines.append(f"| {p} | " + "; ".join(f"{k} {v}" for k, v in r.items()) + " |")
    lines += [
        "",
        "## 3 Dates in the description finer than the field",
        "",
        "| Provider | records | inside the field span | outside the field span | no date field |",
        "|---|---|---|---|---|",
    ]
    for p, c in s["description_dates"].items():
        lines.append(
            f"| {p} | {rec[p]} | {c.get('inside the field span', 0)} | {c.get('outside the field span', 0)} | {c.get('finer date, no date field', 0)} |"
        )
    lines += ["", "Examples:", ""]
    for k, exs in s["description_examples"].items():
        for ex in exs[:1]:
            lines.append(f"- {k}: {json.dumps(ex, ensure_ascii=False)}")
    pc = s["place_cleaning"]
    lines += [
        "",
        "## 4 Place-label cleaning",
        "",
        f"{pc['distinct_labels']} distinct labels, {pc['distinct_after_cleaning']} after stripping prefixes, brackets and question marks and folding case.",
        "",
    ]
    lines += [
        "| Operation | distinct labels | values | examples |",
        "|---|---|---|---|",
    ]
    for op, n in pc["operations_distinct"].items():
        lines.append(
            f"| {op} | {n} | {pc['operations_values'][op]} | "
            + "; ".join(pc["operation_examples"][op][:5]).replace("|", "/")
            + " |"
        )
    lines += ["", "| Comma hierarchy shape | values | examples |", "|---|---|---|"]
    for sh, n in sorted(pc["hierarchy_shapes"].items(), key=lambda kv: -kv[1]):
        lines.append(
            f"| {sh} | {n} | "
            + "; ".join(pc["hierarchy_examples"][sh][:4]).replace("|", "/")
            + " |"
        )
    lines += [
        "",
        "Historical names (values, modern name): "
        + "; ".join(
            f"{k} {v} ({pc['historical_modern'][k]})"
            for k, v in pc["historical"].items()
        ),
        "",
    ]
    lines += [
        "Language variants of one place (values): "
        + "; ".join(f"{k}: {v}" for k, v in pc["exonym_variants"].items()),
        "",
    ]
    lines += [
        f"Place entities with prefLabels in several languages: {pc['entities_with_multilingual_labels']}",
        "",
        f"Akademie records with bilingual role prefixes: {pc['akademie_bilingual_records']}",
        "",
    ]
    lines += [
        "## 5 Places in title or subject of records without a place field",
        "",
        f"Gazetteer of {s['gazetteer_size']} cleaned labels from the holding (at least {GAZETTEER_MIN} occurrences).",
        "",
    ]
    lines += [
        "| Provider | records | without place | named in title | in subject only | in both | none |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in s["providers"]:
        t = s["text_places"].get(p)
        if not t:
            continue
        lines.append(
            f"| {p} | {rec[p]} | {s['no_place'].get(p, 0)} | {t.get('title', 0)} | {t.get('subject', 0)} | {t.get('title and subject', 0)} | {t.get('none', 0)} |"
        )
    lines += ["", "Examples:", ""]
    for p, exs in s["text_place_examples"].items():
        for ex in exs[:2]:
            lines.append(f"- {p}: {json.dumps(ex, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", default="S3")
    parser.add_argument("--samples", type=Path, default=Path("data/samples"))
    parser.add_argument("--open-dir", type=Path, default=Path("data/open"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    parser.add_argument(
        "--name", help="output name, default the stage (detail_<name>.json)"
    )
    args = parser.parse_args(argv)
    errors: list[dict] = []
    detail = Detail(eda._load_spans(args.open_dir))
    for line in eda._iter_stage(args.samples, args.stage, errors):
        try:
            detail.add(line)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            errors.append({"kp_id": line.get("kp_id"), "error": repr(exc)})
    generated = datetime.now(UTC).isoformat(timespec="seconds")
    summary = {
        "generated": generated,
        "stage": args.stage,
        **summarise(detail),
        "errors": errors[:200],
        "error_count": len(errors),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / f"detail_{args.name or args.stage}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    (args.out_dir / f"detail_{args.name or args.stage}.md").write_text(
        render_markdown(summary, args.stage, generated), encoding="utf-8"
    )
    print(f"{sum(summary['records'].values())} records, {len(errors)} errors")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
