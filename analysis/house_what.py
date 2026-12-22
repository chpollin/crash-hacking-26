"""Ask every house what kind of thing its objects are.

The type fields dcType and hasType answer the question. A house writes there what it
likes: a kind of object, a group of kinds, a technique, a topic, or a word that fits
every object. The forms run in the order of how much of the question a value answers.
A record counts once, at its most telling wording.

Four forms are closed word lists and patterns in this file, read off the export. Every
other wording counts as a named kind. That default is the weak point of the rule, so
`READ_FROM` states how far the wordings behind it were read one by one, and `detail`
keeps the share of each house's kinds that this reading covers.

The export carries one term in several languages. `wordings` keeps one of them, the
German one where there is one.

A type field has one name for all five uses, so the field cannot say which one is meant,
and "Grafik" can be a kind, a technique or a department. `meanings` stays empty.

Usage: python -X utf8 -m analysis.house_what
"""

import re
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from analysis.house_records import (
    STATES,
    items,
    map_parts,
    read_part,
    texts,
    vocabularies,
    write,
)

FIELDS = ("dcType", "hasType")
FORMS = [
    {
        "key": "kind",
        "en": "Named kind",
        "de": "Genaue Objektart",
        "rule": "The wording names a kind of object: Brief, Kupferstich, Zündholzschachtel. "
        "Every wording outside the four lists below counts here.",
    },
    {
        "key": "group",
        "en": "Group of kinds",
        "de": "Sammelbegriff",
        "rule": "The wording covers several kinds: Grafik, Archivalien, Preserved Specimen.",
    },
    {
        "key": "feature",
        "en": "Technique or feature",
        "de": "Technik oder Merkmal",
        "rule": "The wording says how the object is made or looks: Malerei, schwarz-weiß, gebrannt.",
    },
    {
        "key": "topic",
        "en": "Topic or occasion",
        "de": "Thema oder Anlass",
        "rule": "The wording says what the object shows or belongs to: Landschaft, exhibition openings.",
    },
    {
        "key": "generic",
        "en": "All-purpose word",
        "de": "Allgemeinwort",
        "rule": "The wording fits any object or files it in the house: Museumsobjekt, Bild, file.",
    },
]
ORDER = [form["key"] for form in FORMS]
UNDECIDED = (
    "Not decided for this question: the type field has one name for all five uses."
)
MEANINGS = [
    {
        "key": "field",
        "en": "Named by the field",
        "de": "Das Feld sagt es",
        "rule": UNDECIDED,
    },
    {
        "key": "wording",
        "en": "Named in the wording",
        "de": "Der Wortlaut sagt es",
        "rule": UNDECIDED,
    },
    {"key": "open", "en": "Open", "de": "Offen", "rule": UNDECIDED},
]
# The wordings that decide at least this many records as a kind were all read.
READ_FROM = 100


def _words(block: str) -> frozenset[str]:
    """Read a word list, one wording per line or separated by a semicolon."""
    return frozenset(
        word.strip().casefold() for word in re.split(r"[;\n]", block) if word.strip()
    )


GENERIC = _words("""
    Museumsobjekt; Historisches Artefakt; Artefakt; Kulturartefakt; Objekt
    Physisches Objekt; Gegenstand; Gegenstände; Sammel- oder Ausstellungsstück
    Image; Bild; Bilder; Text; Video; Visuelles Material; Collection; Daten; JPG; file
    Archiv; KEDI; Externe; Exterrne; EXTERN angelieferte AP; container; Sonstiges; sonstige
    1 Kunstobjekt; Werk; Werke; Inventar; Arbeitsmittel; 3D; Rarum; Zahnmuseum
""")
# Season folders of the Konzerthaus, "AP 2016/17". The abbreviation is a filing word.
GENERIC_PATTERN = re.compile(r"AP (?:\d{4}/\d{2}|KH/)", re.I)

GROUP = _words("""
    Preserved Specimen; mineralogical specimen; Grafik; Graphik; Grafisches Blatt
    Druckgrafik; Druckgraphik; Druckgrafiken; Originalgrafik; Gebrauchsgrafik; Druck; Drucksachen
    druckgraphischen Blättern; druckgraphisches Blatt; visual works; Dokumentengattungen für Musik
    Archivalien; Archivalie; Archivale; Archivobjekt; Archivgut; Dokument; Dokumente
    document; Schriftstück; Schriften; Publikation und Druckerzeugnis; Publikation; Musikalien
    Korrespondenz; Korrespondenz, Schriftverkehr; Schriftverkehr; Kunst; Kunstgewerbe; Textil; Textilie
    Textilien; Fußbekleidung; Kopfbedeckungen; Gewandschmuck; Modebeiwerk; Münzen Medaillen und Geldwertzeichen
    archäologisches Objekt; Archäologische Funde; Kleinfund; Skulpturen, Objekte, Installationen
    Ritualobjekt; Alltagsobjekt; Kultgegenstand; Kultgegenstände; Ziergegenstand; Behältnis; Behälter
    Gefäß; Gefäße; Geräte; Gerät; Werkzeug; Werkzeuge; Handwerkzeug; hardware; Waffe; Waffen; Schmuck; Geschirr; Mobiliar; Kosmetik
    Historisches Mobiliar; Hausrat; Hausgerät; Audiovisuelle Medien; Fahrzeuge
    Fahrzeugteile, Geräte; Geologische und mineralogische Sammlungen; Kleidung, Tracht
    Zoologische Präparate und Sammlungen; Übrige persönliche Erinnerungsstücke; Souvenirs; Zubehör
    Gebrauchsgegenstände-Varia; Kunstgewerbe-Varia; Uhren - Varia; Zeughaus-Varia; Küchengeräte
    Bestandteile; Objektbestandteil; Entwürfe und Pläne; Quelle; Erinnerungsgegenstände; Vorleistungsgut
    Fotos (von Gebäuden, Ereignissen, ...), Dokumente, Bücher, ...
    Gegenstände persönlicher Andacht; Übrige Gattungen der Bildenden Kunst; Persönlichkeitsdokumente
""")

GROUP_PATTERN = re.compile(
    # The Architekturzentrum records buildings, and "Bildung Wohnbauten" is a kind of building.
    r".*(?:Wohn|Sakral|Kultur|Sonder)bauten\b|.*\bEinfamilienhaus\b|"
    r"\w*kleidung(?:, Tracht\b.*)?$|\w+ Gerätschaften|Badergerätschaften|Spitalausstattungen|Schulmobiliar"
    r"|(?:Geräte|Werkzeuge)(?: und Geräte)? für |Werkstatteinrichtung |Bau- und Einrichtungsteile ",
    re.I,
)

FEATURE = _words("""
    schwarz-weiß; schwarzweiß; schwarz weiß; farbig; fabrig; Farbe; color; einfarbig; mehrfarbig; Sepia
    koloriert; handkoloriert; belebt; illustriert; mit Mitteilung; ohne Mitteilung; gelaufen; Fragment
    nicht gelaufen; handschriftlich; maschinschriftlich; Mikroform; Bibliophile Ausgabe
    Zeichenkunst; Bildhauerei; Weberei; Stickerei; Buchkunst; Glaskunst; Malerei, Zeichnung
    Grafik, Malerei; Chinoiserie; die stamping; Bronze (Buntmetalllegierung)
    Kartographie; Reprographie; Fotomontage; Autotypie; Schabtechnik; Punktiermanier; Tusche
    graphite pencils; gouache (technique); Klischee; Eisen; Stein; Metall; Porzellan; Glas; Silber; Keramik
    Erze; Mineralien und Erze; Erden und Steine; Hanf- und Flachsfasern; Salpeter; Zinnmontierung
    Hohlglas; Edelmetallarbeiten; Buntmetalllegierung; Knochen; Holz; Papier; Handarbeit; Nähen; Weben; Sticken
""")
FEATURE_PATTERN = re.compile(
    # The illustration note of the library catalogue: "Ill., Kt.", "2 Ill. (Kupferst.)", "Zahlr. Ill."
    r"\[?(?:(?:\d+|[Zz]ahlr\.|[Üü]berw\.|nur|teilw\.)\]? )?"
    r"(?:Ill\.|Illustrationen|graph\. Darst|Frontisp|Portr\.|Kt\.|Notenbeisp|Diagramme|Port\.|Tab\.|Tfl?\.|S\.$)"
    r"|\d+ (?:Illustration|Karten?\b)|(?:Illustration|Karten?) \(.*(?:Kupfer|Holzschn)|Druckerm\."
    r"|.*\b(?:Ill|Kupfert|Kupferst|Holzschn|Bl)\."
    # Painting as an activity: "Malerei", "Buchmalerei". The motif "Landschaftsmalerei" is a topic.
    r"|(?!Landschafts)(?:\w+, |[\w-]+)?[Mm]alerei$"
    # A process: "Diapositivverfahren schwarz-weiß", "Ätzverfahren (Radierung, ...)"
    r"|\w*verfahren\b"
    # A participle that names its material: "gebrannt, Glasurbrand (Keramik)", "bemalt (Holz)"
    r"|(?:\w+ )?[a-zäöü]+t, .*\((?:Keramik|Holz|Papier|Metall)\)$"
    r"|(?:kalt )?(?:ge|be|ver|glas|kolor|mod|mont|grav)\w*(?:t|en), ?\w*.*$"
    r"|(?:kalt )?(?:ge|be|ver|glas|kolor|mod|mont|grav)[a-zäöüß]*(?:t|en) \(.*\)$"
    r"|\w+dekor \(Keramik\)$|Gmundner Keramik:"
    r"|(?:Öl|Tempera|Feder) (?:auf|in) ",
)

# Works and vessels whose word alone would name a material or an activity.
NAMED_ALL_THE_SAME = _words("Glas <Gefäß; Buchmalerei (visuelles Werk)")

TOPIC = _words("""
    exhibition openings; performances; exhibitions; discussies; tours; presentations
    musical performances; concerts; group exhibitions; dramatic readings; workshops; art exhibitions
    festivals; conferences; closing ceremonies; celebrations; markets; premieres; film festivals
    art interventions; parties; solo exhibitions; art festivals; auctions; journeys; fairs; rallies
    art education; music festivals; showings; previews; fashion shows; Filmkunst; memorial services
    Benediktiner; Franziskaner; Huzulen; Ruthenen; Goralen; Brauch; Fest; Handwerk; Beichte; Religion
    Glaube; Christentum; Antirassismus; Antisemitismus; Kolonialismus; Sexismus; Erotik; Tourismus
    Armeeverpflegung; Wunderheilung; Schutz und Segen; Osterbeichte; Ostern; Winter; Fasching
    K. u. k. Ostasienexpedition 1868-1870; Türkenbelagerung Hietzing; Revolution 1848/1849; Tod
    Ansichtskartensport; Haushalt; Volksschauspiel; Feldarbeit; Armut und Krankheit; Wallfahrt
    Ursprungslegende; Ritualmordlegende; Almosen; Coronapandemie; Familie; Kindheit; Theater
    Anthropomorphismus; Markt und Handel; Empirische Forschung; Tirol; Steiermark; Burgenland
    Oberösterreich; Galizien; Bukowina; Mähren; Krain; Ungarn; Bulgarien; Schweden; Niederlande
    technology; architecture; Ausstellung; Kongress; Architektur; Archäologie; numismatics; Optik; Funeralia
    Porträt; Portrait; Personenporträt; Porträts; Panorama; Ausblick; Abendstimmung; Abendstiummung
    Landschaftsmalerei; Stillleben; Gruppenfoto; Topografische Ansicht
    Non-Objective Art
    Gemischte Nutzung; Bildung; Konsum
    Verkehr und Infrastruktur; Büro und Verwaltung; Industrie und Gewerbe; Hotel und Gastronomie
    Gesundheit und Soziales; Sport, Freizeit und Erholung; Banken und Börsen; Forschung
    Landwirtschaft; Ausstellungen und Messen; Parkanlagen und Platzgestaltung; Denkmäler
    Design und Kunsthandwerk; Skatepark; Gletscher; Zahnmuseum
    Abwehr oder Antun von Unheil; Aderlass- und Schröpfkuren; Advent; Amtsträger; Bahnhöfe
    Arzt- und Hebammenwesen; Aufrahmen der Milch; Abrahmen der Milch; Aufwischen, "Kehren", Fegen
    Badekuren; Bewirtung; Botanik, Zoologie; Buttern; Bäckerei: Brotbäckerei; Dienstleistungsgewerbe
    Berufskunde Erzbergbau; Einzeldarstellungen biblischer Figuren; Epiphanias, Dreikönige; Feldbau
    Eissport, Eisschnelllauf, Eisspielarten; Epidemien- und Seuchenbekämpfung; Fahrleitung; Fahrweg
    Erden- und Steinverarbeitung; Fischerei; Forstwirtschaft Spezialarbeiten; Geburt und Taufe
    Gesellschaft; Gesundheitspflege; Glasverarbeitung; Grabkult; Großvieh, Rindvieh; Hammerschmiede
    Handel; Handwerk, Gewerbe; Hochzeit; Individuum und Gemeinschaft; Jagd; Judentum; Köhlerei
    Katholische Kirche; Kinder und Kinderwelt; Kirchenjahr; Märchen, Fabeln und Sagen
    Metzgerei, Wursterei Varia; Mäuse, Maulwürfe; Insekten; Natur und Umwelt; Persönliche Hygiene
    Oberbau, Brücken, Tunnel; Obrigkeit und Behörden; Physik; Politische Organisationsformen
    Pferde inkl. Saumtiere; Post- und Kommunikationswesen; Rechtssprechung und Strafvollzug
    Reformierte Kirche; Schauräume, Ausstellungen; Schießpulverfabrikation; Schindelmacherei
    Schlitten, Rodeln; Schuhmacherei; Schwimmen und Tauchen; Schädlingsbekämpfung; Sicherungsdienst
    Skilaufen; Spiel und Unterhaltung; St. Nikolaus, 6. Dez.; Steinguss-Herstellung; Strafvollzug
    Tabakrauchen; Taktische Spiele; Textilfaserverarbeitung; Tierhaltung; Transport; Volkskundemuseen
    Telegraph, Telefon, Telex; Vieh- und Warenmärkte; Volksmedizin allgemein; Volksschulen
    Wallfahrtsorte; Wandern, Bergsteigen; Wasserversorgung; Weihnachten; Wäschemachen
    Übrige Dienstleistungsgewerbe; Übrige erden- und steinverarbeitende Gewerbe
""")
SCENE = r"(?:Landschaft|Gebäude|Bauwerk|Innenraum|Park|Person(?:en)?|Tiere?)"
TOPIC_PATTERN = re.compile(
    # What a slide or a photograph shows: "Landschaft mit Personen", "Winteraufnahme", "Innenansicht"
    rf"{SCENE}(?: mit \w+)?$|(?:Gegenstand|Gegenstände|Maschine|Denkmal|Verkehrsmittel) mit \w+$"
    r"|(?!Nebelkammer|Film|Ton|Digital)\w+(?:aufnahme|ansicht|ansichten|darstellung)$|\w+ \(Darstellung\)$"
    r"|Darstellungen von |.*(?:<Motiv>|\(motif\))$|.*, ikonographisch"
    # Two uses of a building at once: "Bildung Gesundheit und Soziales"
    r"|(?:Büro und|Bildung|Gemischte Nutzung|Gesundheit und|Industrie und|Hotel und"
    r"|Verkehr und|Konsum|Denkmäler|Banken und|Sport, Freizeit) ?"
    r"[\w,]* .*(?:Soziales|Gastronomie|Gewerbe|Erholung|Konsum|Forschung|Bildung"
    r"|Infrastruktur|Verwaltung|Platzgestaltung|Nutzung)$"
    # A field of knowledge or custom as a heading: "Geschichte des Ortes und Umgebung"
    r"|(?:Übrige )?Geschichte\b|(?!Urkunde)(?:[\w-]+, )?[\w-]*(?:kunde|geschichte|[Bb]rauchtum|frömmigkeit|wirtschaft"
    r"|kultur|forschung|wesen)\b(?: allgemein|, .*| \(.*)?$",
)
# The values that say themselves that the kind is not known.
UNKNOWN = _words("unbekannt; unknown; Unbestimmbares Objekt; unbestimmt")

# Without a type, another field stands in only where it names a kind outright. Material and
# size alone ("Bronze", "6 x 9 cm") answer another question and leave the record empty.
SUBSTITUTE_FIELDS = ("medium", "format", "extent")
SUBSTITUTE = re.compile(
    r"\b(?:\w*fotografie|\w*photographie|fotos?|\w*fotoplatten?|\w*negativ|\w*dia(?:positiv)?|\w*plakat|\w*postkarte"
    r"|ansichtskarte|\w*druckgrafik|\w*zeichnung(?:en)?|\w*stich|\w*schnitt|\w*radierung|\w*lithogra(?:f|ph)ie"
    r"|aquarell|\w*gemälde|karikatur|\w*plandokument|schaubild|berichte|einzelzettel|\w*handschrift|typoskript"
    r"|manuskript|sonderdruck|monographie|albumseiten?|album[ -]doppelseiten?|brief|druckplatte|glasplatten?)\b",
    re.I,
)
# In these houses the subject of a record without a type names its kind. Elsewhere the
# subject says what an object is about, and "Porträt" or "Karikatur" there is a topic.
SUBJECT_AS_TYPE = {
    "Mariendom Linz": re.compile("Zeichnung"),
    "Internationale Gustav Mahler Gesellschaft": re.compile(
        "Veranstaltungsprogramm|Musikalische Quelle"
    ),
    "Franziskanerkloster Graz": re.compile("Choralbücher"),
    "Dominikanerkonvent, Wien": re.compile("Handschrift"),
    "Austrian Centre for Digital Humanities": re.compile("travel guides"),
    "Franz und Franziska Jägerstätter Institut": re.compile("[Ff]otografie$"),
    "Brenner-Forum – Unterstützungsverein des Forschungsinstituts Brenner-Archiv": re.compile(  # noqa: RUF001
        "Fotografie|Fotoalbum|Kleinplastik|Postkarte|Büste|Putto|Figurenduo"
    ),
}


def _labels(value: object) -> list[tuple[str, str, bool]]:
    """Return (language, wording, is the label of a linked concept) for every type value."""
    found = []
    for item in items(value):
        if isinstance(item, str):
            found.append(("", item.strip(), False))
        elif isinstance(item, dict) and "@value" in item:
            # "deutsch" occurs as a language tag beside "de".
            found.append(
                (
                    str(item.get("@language") or "")[:2],
                    str(item["@value"]).strip(),
                    False,
                )
            )
        elif isinstance(item, dict):
            labels = [
                (language, wording)
                for language, wording, _ in _labels(item.get("prefLabel"))
            ]
            preferred = [
                pair
                for wanted in ("de", "en", "")
                for pair in labels
                if pair[0] == wanted
            ]
            found += [(*pair, True) for pair in (preferred or labels)[:1]]
    return [
        label
        for label in found
        if re.search(r"\w", label[1]) and not label[1].startswith("http")
    ]


def wordings(value: object) -> list[str]:
    """Return the wordings of a type field in one language, in their order, without repeats.

    A linked concept gives one label, German before English before any other. Where the
    house writes a term in German and in other languages, the other languages are left out,
    also where the untagged field or the concept repeats them.
    """
    labels = _labels(value)
    written = {language for language, _, concept in labels if language and not concept}
    kept = "de" if "de" in written else "en" if "en" in written else None
    own = {
        wording.casefold()
        for language, wording, concept in labels
        if language == kept and not concept
    }
    foreign = {
        wording.casefold()
        for language, wording, concept in labels
        if language and kept and language != kept and (not concept or kept == "de")
    } - own
    return list(
        dict.fromkeys(
            wording for _, wording, _ in labels if wording.casefold() not in foreign
        )
    )


@cache
def form_of(wording: str) -> str:
    """Place one wording. A qualifier in brackets is ignored where the word alone is listed."""
    word = wording.strip("[]<>? ").casefold()
    bare = re.split(r"\s*[(\[<]", word, maxsplit=1)[0]
    if word in UNKNOWN:
        return "unknown"
    if word in NAMED_ALL_THE_SAME:
        return "kind"
    for form, listed, pattern in (
        ("generic", GENERIC, GENERIC_PATTERN),
        ("group", GROUP, GROUP_PATTERN),
        ("feature", FEATURE, FEATURE_PATTERN),
        ("topic", TOPIC, TOPIC_PATTERN),
    ):
        if word in listed or bare in listed or pattern.match(wording):
            return form
    return "kind"


def substitute(house: str, cho: dict) -> str | None:
    """Name the field that stands in for a missing type."""
    for field in SUBSTITUTE_FIELDS:
        if any(SUBSTITUTE.search(text) for text in texts(cho.get(field))):
            return field
    named = SUBJECT_AS_TYPE.get(house)
    return (
        "subject"
        if named and any(named.search(text) for text in texts(cho.get("subject")))
        else None
    )


def _read(path: Path) -> tuple[dict, list[str]]:
    """Count one part of the export. The keys start with the house and the name of the count."""
    counts, examples, filled = Counter(), {}, []
    for record in read_part(path):
        house, cho = record["house"], record["cho"]
        counts[house, "n"] += 1
        by_field = {field: wordings(cho.get(field)) for field in FIELDS}
        words = list(
            dict.fromkeys(word for found in by_field.values() for word in found)
        )
        if not words:
            field = substitute(house, cho)
            counts[house, "aside" if field else "empty"] += 1
            if field:
                counts[house, "asideFields", field] += 1
            continue
        placed = {word: form_of(word) for word in words}
        known = [word for word in words if placed[word] != "unknown"]
        if not known:
            counts[house, "unknown"] += 1
            continue
        filled.append(record["id"])
        best = min(known, key=lambda word: ORDER.index(placed[word]))
        form = placed[best]
        counts[house, "filled"] += 1
        counts[house, "forms", form] += 1
        counts[house, "decides", form, best] += 1
        for use in {placed[word] for word in known}:
            counts[house, "uses", use] += 1
        for word in known:
            counts[house, "top", word] += 1
        for field, found in by_field.items():
            if found:
                counts[house, "fields", field] += 1
        links = vocabularies([cho.get(field) for field in FIELDS])
        for name in [*links, *(["any"] if links else [])]:
            counts[house, "linked", name] += 1
        title = next(iter(texts(cho.get("title"))), "")
        field = next(field for field, found in by_field.items() if best in found)
        # The shortest telling title serves as the example, the id breaks a tie.
        candidate = (not 4 <= len(title) <= 70, len(title), record["id"], title, field)
        examples[house, form, best] = min(
            candidate, examples.get((house, form, best), candidate)
        )
    return {"counts": counts, "examples": examples}, filled


def _ranked(counts: Counter) -> list[tuple[str, int]]:
    """Sort by frequency and then by wording, so that two runs give the same order."""
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))


def _examples(house: str, decides: dict[str, Counter], examples: dict) -> list[dict]:
    """Show the two wordings that decide most records of each form."""
    shown = []
    for form in ORDER:
        for word, _ in _ranked(decides[form])[:2]:
            *_, record, title, field = examples[house, form, word]
            shown.append(
                {
                    "form": form,
                    "field": field,
                    "value": word,
                    "title": title,
                    "id": record,
                }
            )
    return shown


def build() -> tuple[dict, list[str]]:
    counts, examples, filled = Counter(), {}, []
    for part, ids in map_parts(_read):
        counts.update(part["counts"])
        for key, candidate in part["examples"].items():
            examples[key] = min(candidate, examples.get(key, candidate))
        filled += ids
    tables: dict = defaultdict(Counter)
    decides: dict = defaultdict(lambda: defaultdict(Counter))
    for (house, name, *rest), number in counts.items():
        if name == "decides":
            decides[house][rest[0]][rest[1]] = number
        else:
            tables[house, name][rest[0] if rest else name] = number
    spread = Counter(
        word
        for (_, name), table in tables.items()
        if name == "top"
        for word in {word.casefold() for word in table}
    )
    read = Counter()
    for forms in decides.values():
        read.update(forms["kind"])
    houses = {}
    for house in sorted({key[0] for key in counts}):
        top = _ranked(tables[house, "top"])
        states = {state: counts[house, state] for state in STATES}
        kinds = decides[house]["kind"]
        houses[house] = {
            "n": counts[house, "n"],
            **states,
            "forms": {
                form: tables[house, "forms"][form]
                for form in ORDER
                if tables[house, "forms"][form]
            },
            "meanings": {},
            "fields": dict(_ranked(tables[house, "fields"])),
            "linked": {"any": 0, **dict(_ranked(tables[house, "linked"]))},
            "top": [list(pair) for pair in top[:10]],
            "examples": _examples(house, decides[house], examples),
            "detail": {
                "wordings": len(top),
                "sharedWordings": sum(spread[word.casefold()] > 1 for word, _ in top),
                "topShare": round(top[0][1] / states["filled"], 4) if top else 0,
                "uses": {
                    form: tables[house, "uses"][form]
                    for form in ORDER
                    if tables[house, "uses"][form]
                },
                "kindsRead": sum(
                    number for word, number in kinds.items() if read[word] >= READ_FROM
                ),
                "asideFields": dict(_ranked(tables[house, "asideFields"])),
            },
        }
    result = {
        "question": "what",
        "forms": FORMS,
        "meanings": MEANINGS,
        "houses": houses,
    }
    return result, filled


def main() -> None:
    result, filled = build()
    write(result, filled)
    houses = result["houses"].values()
    for state in ("n", *STATES):
        print(
            f"{state:8}{sum(house[state] for house in houses):>12,}  {sum(house[state] > 0 for house in houses)} houses"
        )
    for form in ORDER:
        with_form = [house["forms"].get(form, 0) for house in houses]
        print(
            f"{form:8}{sum(with_form):>12,}  {sum(number > 0 for number in with_form)} houses"
        )


if __name__ == "__main__":
    main()
