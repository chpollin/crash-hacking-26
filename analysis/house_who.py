"""Count per house who is named as having made, or helped to make, an object.

Reads data/house-records through analysis.house_records and writes data/house-fields/who.json
and who.ids in the contract of that module. Only creator, contributor and publisher answer
the question. A person in subject is depicted or treated and is counted in `detail` only.

Flow: `learn_words` learns forenames from the export itself, so that
"Krisai Robert" and "Gerold, Wien" can be told from "Robert Krisai" and "Gerold, Paul".
`read_value` turns one supplied value into an Agent, `read_record` joins the values of a
record, `count_part` counts, `build` merges.

Decisions:
- "Anonym" counts as unknown. It names nobody, and houses that use both words (Albertina
  "Anonym" and "unbestimmt") do not say what separates them. `detail` keeps the wordings.
- A stand-in ("Venezianisch", "Mitarbeiter:in des Museums") is an answer of its own form.
- Dates of an organisation count like life dates, because the entities do not separate them.
- Dates behind a role ("Entwurf: Wien, 1814-1829") date the making, not the person.
- `meanings` rank wording over field over open: one stated role is enough for a record.
- A trade word inside a firm's name ("Druckerei Sommer") is a name, not a stated role.

Usage: python -X utf8 -m analysis.house_who
"""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from pathlib import Path

from analysis.house_records import (
    addresses,
    items,
    map_parts,
    read_part,
    texts,
    vocabularies,
    write,
)

FIELDS = ("creator", "contributor", "publisher")
FORMS = [
    {
        "key": "dated",
        "en": "Name with life dates",
        "de": "Name mit Lebensdaten",
        "rule": "The wording or the linked entity gives years of birth, death or existence.",
    },
    {
        "key": "inverted",
        "en": "Surname first",
        "de": "Nachname zuerst",
        "rule": "Surname, then forename or initials, with or without a comma.",
    },
    {
        "key": "direct",
        "en": "Name as spoken, or a firm",
        "de": "Name wie gesprochen oder Firma",
        "rule": "Any other name of a person or organisation, also with its town.",
    },
    {
        "key": "standin",
        "en": "Description instead of a name",
        "de": "Umschreibung statt Name",
        "rule": "Region, school, workshop, circle, monogrammist, staff, self-published or 'various'.",
    },
    {
        "key": "key",
        "en": "Number without a name",
        "de": "Nummer ohne Namen",
        "rule": "Only an identifier arrives, without a readable name.",
    },
]
MEANINGS = [
    {
        "key": "field",
        "en": "The field says it",
        "de": "Das Feld sagt es",
        "rule": "Named in creator or publisher, no role stated with the name.",
    },
    {
        "key": "wording",
        "en": "The value says it",
        "de": "Der Wert sagt es",
        "rule": "The wording or the entity states a role ('Fotograf', 'Engraver').",
    },
    {
        "key": "open",
        "en": "Nobody says it",
        "de": "Niemand sagt es",
        "rule": "Named in contributor only, without a role.",
    },
]
RANK = {form["key"]: rank for rank, form in enumerate(FORMS)}

# Words that open a stated role: "(Entwurf: Wien, 1903)", "Fotograf: M. Müller", "(Maler)".
ROLE = (
    r"(?:Erst)?(?:(?:Porzellan|Fass|Architektur|Glas|Miniatur)?maler|(?:Kupfer|Holz|Model|Stahl)?stecher"
    r"|entw[uü]rf|ausführ|(?:f|ph)otogra|auftrag|manufaktur|druck|holzschn|produ[kz]|(?:Kunst|Foto|Postkarten-?)?verl[ae]g"
    r"|herstell|beteiligt|herausgeb|schule|kopi|aussteller|lithogra|illustrat|autor|empfänger|(?:Weiß)?dreher"
    r"|absender|künstler|bildende|atelier|gra[fp]h?i[kc]|design|händler|kunsthä?and|inspiration|abgebildete|dargestellte"
    r"|modell|verfasser|vertrieb|zeich(?:ner|nung)|radierer|inhaber|kolorist|papiermühle|reda[kc]t|(?:Orgel|Instrumenten)bauer"
    r"|buchbind|vorlage|sammler|graveur|keramik|übersetz|agentur|adressat|architekt|veredel|bildhauer|baumeister"
    r"|stuk|bauherr|konservator|schriftst|unterzeichn|topogra|komponist|planer|statik|mitarbeit|masterplan"
    r"|regie|vortragend|redner|typogra|veranstalter|kurator|formschneid|schriftleit|text|aufnahme|director|students|umsetzung|leitung)"
)
ROLE_PHRASE = re.compile(
    ROLE + r"[\w:*./-]*(?:\([\w?]+\))?(?: (?:(?:des|der|nach|von|und|u\.|/|\(\?\)"
    r"|stoff|dekor|form|einband|abgebildeten|dargestellten|objekts|werks|person|körperschaft"
    r"|leitung|umsetzung|künstler\w*|animator)|" + ROLE + r"[\w:*]*))*",
    re.I,
)
# These roles name somebody who did not make the object.
OTHER_ROLE = re.compile(r"(?:abgebildete|dargestellte) person|empfänger|adressat", re.I)
OTHER_OCCUPATION = {
    "Dedicatee",
    "Addressee",
    "Honoree",
    "Publication place",
    "Distribution place",
}
VAGUE_OCCUPATION = {"Contributor", "Creator", "Other"}
ALSO = re.compile(r"\W*(?:auch|eigtl|eigentl|geb|vorm|recte|früher|dekliniert)", re.I)
RELATION = re.compile(
    r"(?:(?:Formerly )?attributed to |(?:Ehemals )?zugeschrieben an )?"
    r"(?:(?P<near>werkstatt|workshop|umkreis|circle|schule|school|nachfolger|follower|in der art|in the manner)"
    r"|(?:part of a |teil)?(?:kopie|copy)|abguss|cast|nach|after)\b[^:(]{0,30}:\s+",
    re.I,
)
ATTRIBUTED = re.compile(
    r"(?:Formerly )?attributed to:?\s+|(?:Ehemals )?zugeschrieben an:?\s+", re.I
)
STATED_BEHIND = re.compile(
    r",\s*(?:Verlag|Druck|Herausgeber|Verleger)$|\[(?:Unterzeichner|Adressat|Stecher)\]"
    r"|^Maler (?:Nr\.|u\. )|^Graveurmeister, |^Wei(?:ss|ß)dreher |^Herausgegeben (?:vo[nm]|v\.) "
    r"|(?:; |, \w+er )(?:Komponist|Maler|Bildhauer|Architekt|Organist)\b"
    r"|\b(?:sc|sculp|del|delin|fec|pinx)\.(?=\W|$)"
)
# Imprints state who printed, paid or sold: "gedruckt bey", "sumptibus", "Selbstverl."
IMPRINT = re.compile(
    r"\W*(?:gedruckt|typis|druck(?: (?:und|u\.|v\.|von|der|d\.)|:)|sumpt|impens|excud|(?:im )?(?:selbst|eigen)-?verl|in [ck]ommission (?:be|d|in)|verl(?:ag|\.) (?:v|d)"
    r"|im verlage|auf kosten|ex (?:officina|typogr)|zu (?:finden|haben)|aus der)",
    re.I,
)

_NOBODY = r"(?:anonym(?:e|er|us|ous|o)?|an[oó]nimo|anonyme\*r|unbekannt(?:e|er|es|e\*r)?|unknown|unbestimmt|unclear)"
UNKNOWN = re.compile(
    rf"{_NOBODY}(?: (?:unbekannt|collectors?|artist|maker|{ROLE}[\w:*]*))?(?:, ?\d\d?\. ?jahrhundert| \d\d?\. jahrhundert| & unclear)?"
    r"(?: \((?:unbekannt|person|organisation|rechtsträger)?\))?"
    r"|(?:hersteller|verlag|verleger|drucker|urheber|verfasser|autor) (?:nicht ermittel(?:bar|t)|unbekannt)(?: \(rechtsträger\))?"
    r"|unknown rights holder \(legal entity\)|nicht ermittel(?:bar|t)|kein eintrag|sine collectore|illegible|unleserlich|n\. ?n\.?|\?+",
    re.I,
)
UNKNOWN_IMPRINT = re.compile(
    r"s\. ?[nl]\.?(?: ?i\.)?|o\. ?v\.|sine nomine|kein verlag ermittelbar|ohne verlagsangabe",
    re.I,
)
# "Selbstverl. d. Verf., Wien" says that the author published, and names nobody.
SELF_PUBLISHED = re.compile(
    r"(?:im )?(?:selbst|eigen)-?verl(?:ag|\.)?(?: (?:d\.|des|der) (?:verf|hrsg|autor|herausgeb)\w*\.?)?"
    r"|(?:(?:der|the) )?(?:verfasser|verf\.?|autor|author)",
    re.I,
)
RESOLVED = re.compile(rf"{_NOBODY}\s*[(\[](?:vermutlich )?(.{{4,}})[)\]]", re.I)
# Provisional entries of a plant database, and cultures or graves in a maker field.
NO_AGENT = re.compile(
    r"(?:REFLORA )?provisional entry|\w+(?:-K|k)ultur|Tumulus .*|Wachau, Niederösterreich|\d{4}-\d{4} \(\w+\)"
)
STANDIN = re.compile(
    r"(?:(?:mittel)?italien|venezian|bologne[sn]|lombard|neapolitan|florentin|bayer|genue[sn]|chines|ind|nord|engl|span|umbr"
    r"|ferrares|toskan|französ|niederländ|österreich|japan|römi?|fläm)isch|deutsch"
    r"|(?:Meister|Maître) (?:der|des|von|mit|m\.|au|aux|de|du|[A-Z.]{1,4}(?:\W|$)).*|Meisterder.*|\w+er Meister(?: um .*)?|\w+ischer (?:Künstler|Maler|Bildhauer|Stecher)|Tarocchimeister|Caravaggist"
    r"|Monogrammist\b.*|Schule von .*|Umkreis .*|\w+-Werkstatt|Künstlerkreis .*"
    r"|(?:verschieden|divers|div\.|various|wechselnde|mehrere|multiple|mitarbeiter|studierende|schüler(?:innen|:innen)|kinder der|collectores indigeni|personal )\w*.*"
    rf"|{_NOBODY} ?.+",
    re.I,
)
KEY = re.compile(r"(?:\w*ID\W*)?[\d\W]*\d[\d\W]*|https?://\S+", re.I)
LIFE = re.compile(
    r"(?<!\d)\d{3,4}\??\s?[-\u2013]\s?(?:(?:nach|um|vor|ca\.) ?)?(?:\d{3,4}|\?)(?!\d)|(?:\bgeb\. |\* ?)\d{4}"
)
LIFE_KEYS = (
    "date",
    "begin",
    "end",
    "dateOfBirth",
    "dateOfDeath",
    "biographicalInformation",
)
FORENAME = re.compile(r"([^,]+), ?([^\W\d_][\w'\u2019-]+)(?= |$)")
INITIAL = re.compile(r"(?!(?:Co|Dr|St|A\. ?G|S\. ?A)\.)(?:[^\W\d_][a-z]?h?\.[ -]?)+")
LISTED = re.compile(r"[^\W\d_]{2,}, ?" + INITIAL.pattern)
NUMERAL = re.compile(r"[IVX]+\.")
COMPANY = re.compile(
    r"Aktiengesellschaft|\bA\.? ?-?G\b|\bG\.? ?m\.? ?b|\bS\. ?A\.|(?:&|u\.) Co|\bInc\.|\bLtd|['\u2019]s "
)
# "Meister, Lucius und Brüning" are three partners, not one person.
FIRM_TAIL = re.compile(r"[^,]+ (?:und|u\.|&|et) [^,]+")
# "Loecker, ..." and "Martinet, L ....." leave the forename open.
CLOSED = re.compile(r"[^,]+, ?(?:[^\W\d_]{1,2} ?)?\.{2,}")
PARTICLES = {"von", "van", "de", "zu", "vom", "der", "da", "di", "del", "jun.", "sen."}
TITLES = {
    *("Abt", "Bischof", "Erzbischof", "Erzherzog", "Firma", "Frau", "Graf", "Herr"),
    *("Herzog", "Kaiser", "Kaiserin", "König", "Königin", "Meister", "Papst", "Propst"),
    *("Atelier", "Pater", "Dr.", "Prof.", "Foto", "Photo", "Verlag", "Sankt", "St."),
    *("Sir", "Fra", "Kardinal", "Kardinallegat", "Prior", "Gebrüder", "Brüder"),
    *("Galerie", "Imprimerie", "Stift", "Erzherzogin", "Etablissements", "Prinz"),
    *("Museum", "Institut", "Bibliothek", "Club", "Studio", "Druck", "Buchhandlung"),
    *("Orfèvrerie", "Papierhandlung", "Uhrenfabrik", "Postkartenverlag", "Mme"),
    *("Sohn", "Söhne", "Witwe", "Erben", "Comp", "Cie", "Nachfolger"),
    *("Pfarrer", "Bruder", "Schwester", "Oberlehrer", "Fotograf", "Druckerei"),
}
AUTHORITY_ID = re.compile(
    r"d-nb\.info/(gnd)/([\dX-]+)|(viaf)\.org/(?:viaf/)*(\d+)"
    r"|vocab\.getty\.edu/(?:page/)?(ulan)/(\d+)|(wikidata)\.org/\w+/(Q\d+)|(arche)\.acdh\.oeaw\.ac\.at/api/(\d+)"
)


@dataclass(frozen=True, eq=False)
class Words:
    """What the export itself teaches about the words behind a comma.

    Compared by identity: `read_text` caches by it, and comparing sets costs minutes.
    """

    given: frozenset[str]
    towns: frozenset[str]

    def __contains__(self, word: str) -> bool:
        return word in self.given or word in self.towns or word in TITLES


@dataclass(frozen=True)
class Agent:
    """One supplied value: what it says (`state`), how (`form`) and with which role."""

    wording: str
    name: str
    state: str
    form: str = ""
    order: str = ""
    role: bool = False
    dated: str = ""


def _part_names(path: Path) -> dict:
    """Collect what stands behind the first comma: forenames in creators, towns in imprints."""
    persons, surnames, towns = defaultdict(set), defaultdict(set), Counter()
    for record in read_part(path):
        cho = record["cho"]
        for item in (i for f in FIELDS[:2] for i in items(cho.get(f))):
            entity = isinstance(item, dict) and "id" in item
            for label in texts(item):
                hit = FORENAME.match(label)
                if not hit or not hit[2][0].isupper():
                    continue
                if entity and item.get("date"):
                    persons[hit[2]].add(item["id"])
                elif " " not in hit[1]:
                    surnames[hit[2]].add(hit[1])
        for imprint in texts(cho.get("publisher")):
            town = imprint.rpartition(",")[2].strip(" []").split()
            towns.update(town[:1])
    return {"persons": persons, "surnames": surnames, "towns": towns}


def learn_words() -> Words:
    """Learn forenames and towns from what the export writes behind a comma.

    A word is a forename when two dated persons or two undated surnames stand before it.
    Towns stand there too ("Zaunrith, Salzburg"), so words that mostly close an imprint are
    out, as are words behind a forename ("Johann, Abt von Wilten").
    """
    persons, surnames, towns = defaultdict(set), defaultdict(set), Counter()
    for part in map_parts(_part_names):
        towns.update(part["towns"])
        for merged, key in ((persons, "persons"), (surnames, "surnames")):
            for word, seen in part[key].items():
                merged[word] |= seen
    # The hundredfold keeps "Anton" (many printers) and drops "Paris" (Paris Bordone).
    sure = {
        w for w, ids in persons.items() if len(ids) > 1 and towns[w] < 100 * len(ids)
    }
    also = {
        word
        for word, heads in surnames.items()
        if len(heads) > max(1, towns[word]) and 2 * len(heads - sure) >= len(heads)
    }
    given = frozenset(sure | also - TITLES)
    return Words(given, frozenset(w for w, n in towns.items() if n > 4) - given)


def split_role(text: str) -> tuple[str, str]:
    """Split "Bruno Reiffenstein (Verlag: Wien, vor 1908)" into name and stated role.

    Parentheses nest ("Wien (?)") and can stand before the role ("(1868-1918)"), so the
    outer groups are walked instead of matched.
    """
    depth = start = 0
    for place, sign in enumerate(text):
        if sign == "(":
            start = place if depth == 0 else start
            depth += 1
        elif sign == ")" and depth:
            depth -= 1
            inner = text[start + 1 : place].strip()
            lead = re.split(r"[:;,\d]", inner, maxsplit=1)[0].strip()
            stated = ROLE_PHRASE.fullmatch(lead) or (
                re.match(r"(?:[^:]{0,60}[^:\s])?:(?: |$)", inner)
                and not ALSO.match(inner)
            )
            if depth == 0 and stated:
                return (text[:start].strip() or text[place + 1 :].strip()), inner
    lead, colon, rest = text.partition(":")
    if colon and rest.startswith(" ") and ROLE_PHRASE.fullmatch(lead.strip()):
        return rest.strip(), lead.strip()
    return text.strip(), ""


def _behind_comma(words: list[str], tail: str, known: Words, imprint: bool) -> bool:
    """Tell a forename ("Friedell, Egon") from a town, a title or a second firm."""
    lead = tail.split()[0].strip(",;&?") if tail.split() else ""
    if not lead or not words or FIRM_TAIL.fullmatch(tail):
        return False
    if lead.split("-")[0] in known.given:
        return len(words) == 1 or words[0] not in known.given
    if imprint:
        return False
    plain = (
        lead[0].isupper() and len(tail.split()) < 5 and not re.search(r"[&\d:]", tail)
    )
    # "Kremer von Auenrode, Lodvina" is one surname; "Jäkkle, Kellner des Richters" is none.
    one_name = words[0] not in known and (len(words) == 1 or words[1] in PARTICLES)
    one_name = one_name and not {"des", "der"} & set(tail.split())
    return bool(plain and one_name and lead not in known)


def name_order(name: str, known: Words, imprint: bool = False) -> str:
    """Tell "Krisai Robert" and "Pohl,J.B.E." (inverted) from "Bruno Kreisky" (direct).

    An imprint ends on a town, often a rare one, so only learned forenames count there.
    """
    plain = re.sub(r"\[[^\]]*\]", " ", name)
    if not re.search(r"\w", plain):
        plain = re.sub(r"[\[\]]", "", name)
    listed = (
        re.match(r"[^,]*" + LISTED.pattern, plain) if imprint else LISTED.search(plain)
    )
    if listed or CLOSED.match(plain):
        return "inverted"
    head, _, tail = plain.partition(",")
    words = head.strip(" ?;").split()
    if _behind_comma(words, tail, known, imprint):
        return "inverted"
    if (
        not 2 <= len(words) <= 4
        or words[0] in known.given
        or words[0] in TITLES
        or "." in words[0]
        or COMPANY.search(head)
        or any(NUMERAL.fullmatch(word) for word in words)
    ):
        return "direct"
    rest = [word for word in words[1:] if word not in PARTICLES]
    fits = rest and all(
        word.split("-")[0] in known.given or INITIAL.fullmatch(word) for word in rest
    )
    return "inverted" if fits and words[0][0].isupper() else "direct"


@lru_cache(maxsize=400_000)
def read_text(text: str, imprint: bool, known: Words) -> Agent:
    """Read one wording. `imprint` marks publisher values, which end on a town."""
    near = RELATION.match(text)
    rest = text[near.end() :] if near else ATTRIBUTED.sub("", text, count=1)
    name, role = split_role(rest)
    stated = bool(near or role or STATED_BEHIND.search(name))
    stated = stated or bool(imprint and IMPRINT.match(name))
    agent = Agent(text, name, "named", role=stated)
    bare = re.sub(r"[\[\]]", "", name).strip(" ;,")
    head = bare.split(",")[0].strip() if imprint else bare
    if not re.search(r"[\w?]", name):
        return replace(agent, state="aside" if role else "nothing")
    if NO_AGENT.fullmatch(bare) or OTHER_ROLE.match(role):
        return replace(agent, state="aside")
    if UNKNOWN.fullmatch(head.rstrip("?") or "?") or (
        imprint and UNKNOWN_IMPRINT.fullmatch(head)
    ):
        return replace(agent, state="unknown")
    if KEY.fullmatch(name):
        return replace(agent, form="key")
    # "Utagawa (Schule)" is a school of printmakers, "Kunstgewerbeschule (Schule)" is not.
    school = role == "Schule" and "schule" not in name.lower()
    resolved = RESOLVED.fullmatch(name)
    circle = STANDIN.fullmatch(bare) or school or (near and near["near"])
    circle = circle or (imprint and SELF_PUBLISHED.fullmatch(head))
    if circle and not resolved:
        return replace(agent, form="standin")
    order = name_order(resolved[1] if resolved else name, known, imprint)
    # Values with a role in brackets are written as spoken: "Rose Reinhold (Entwurf)".
    if role and "," not in name:
        order = "direct"
    life = LIFE.search(name)
    return replace(
        agent,
        form="dated" if life else order,
        order=order,
        dated="wording" if life else "",
    )


def read_value(value: object, imprint: bool, known: Words) -> list[Agent]:
    """Read one value of a field. An entity without label is read through its id.

    The Albertina uses bare labels as ids ("Anonym", "CornelisGallederÄltere").
    """
    if not isinstance(value, dict) or "@value" in value:
        wordings = texts(value) or list(addresses(value))
        return [read_text(wording, imprint, known) for wording in wordings]
    labels = texts(value.get("prefLabel")) or [str(value.get("id", ""))]
    agents = [read_text(label, imprint, known) for label in labels if label.strip()]
    occupations = set(texts(value.get("professionOrOccupation")))
    own_roles = occupations - VAGUE_OCCUPATION
    alternatives = texts(value.get("altLabel"))
    role = own_roles or any(ROLE_PHRASE.fullmatch(label) for label in alternatives)
    other = occupations and occupations <= OTHER_OCCUPATION
    other = other or any(OTHER_ROLE.fullmatch(label) for label in alternatives)
    life = any(re.search(r"\d", str(value.get(key) or "")) for key in LIFE_KEYS)
    read = []
    for agent in agents:
        if role:
            agent = replace(agent, role=True)
        if other and agent.state == "named":
            agent = replace(agent, state="aside")
        if life and agent.order:
            agent = replace(agent, form="dated", dated=agent.dated or "entity")
        read.append(agent)
    return read


def authority_ids(value: object) -> Iterator[str]:
    """Yield identifiers in one spelling, so that http and https variants meet."""
    for link in addresses(value):
        if hit := AUTHORITY_ID.search(link):
            yield ":".join(part for part in hit.groups() if part)


def read_record(cho: dict, known: Words) -> dict:
    """Join the values of a record into state, form, meaning and what they link to."""
    values = [
        (field, item, read_value(item, field == "publisher", known))
        for field in FIELDS
        for item in items(cho.get(field))
    ]
    agents = [(field, agent) for field, _, read in values for agent in read]
    named = [(field, agent) for field, agent in agents if agent.state == "named"]
    states = {agent.state for _, agent in agents}
    result = {"agents": agents, "named": named, "links": set(), "ids": set()}
    if not named:
        missing = [state for state in ("unknown", "aside") if state in states]
        return result | {"state": (*missing, "empty")[0]}
    for _, item, read in values:
        if any(agent.state == "named" for agent in read):
            result["links"] |= vocabularies(item)
            result["ids"] |= set(authority_ids(item))
    fields = {field for field, _ in named}
    meaning = "open" if fields == {"contributor"} else "field"
    if any(agent.role for _, agent in named):
        meaning = "wording"
    best = min(named, key=lambda pair: RANK[pair[1].form])
    return result | {
        "state": "filled",
        "form": best[1].form,
        "meaning": meaning,
        "best": best,
    }


def _letters(text: str) -> str:
    return re.sub(r"\W", "", text.casefold())


def is_house(name: str, house: str) -> bool:
    """Tell whether a house names itself: "Österreichische Galerie Belvedere, Wien"."""
    own, given = _letters(house), _letters(name)
    return len(given) > 5 and (own.startswith(given) or given.startswith(own))


def any_order(name: str) -> str:
    """Fold a name so that "Ender, Thomas" and "Thomas Ender" meet."""
    flat = unicodedata.normalize("NFKD", name.casefold())
    words = re.findall(r"\w+", "".join(c for c in flat if not unicodedata.combining(c)))
    return " ".join(sorted(words)) if len(words) > 1 else ""


def _example_rank(example: dict) -> tuple:
    """Prefer titles and names of a length that can be read inside the figure."""
    # A comma shows the order at a glance, "Götz A." does not.
    unclear = example["form"] == "inverted" and "," not in example["value"]
    title, value = len(example["title"]), len(example["value"])
    return unclear, abs(title - 25) + abs(value - 15), example["id"]


def _keep_examples(pool: list[dict], limit: int) -> list[dict]:
    """Keep the best records, each value once, so that two examples differ."""
    kept = {}
    for example in sorted(pool, key=_example_rank):
        kept.setdefault(example["value"], example)
    return list(kept.values())[:limit]


def count_part(path: Path, known: Words) -> dict:
    counts, tops = Counter(), Counter()
    names, ids = defaultdict(set), defaultdict(set)
    examples, filled = defaultdict(list), []
    for record in read_part(path):
        house, cho = record["house"], record["cho"]
        read = read_record(cho, known)
        named, state = read["named"], read["state"]
        seen = {("n",), (state,)}
        subjects = [item for item in items(cho.get("subject")) if type(item) is dict]
        if any("Agent" in (item.get("type") or "") for item in subjects):
            seen.add(("detail", "person_as_subject"))
        if state == "unknown":
            unknown = [agent for _, agent in read["agents"] if agent.state == "unknown"]
            seen |= {("unknown_top", agent.name) for agent in unknown}
            if any(agent.role for agent in unknown):
                seen.add(("detail", "unknown_with_role"))
        if state == "filled":
            filled.append(record["id"])
            field, best = read["best"]
            seen |= {("forms", read["form"]), ("meanings", read["meaning"])}
            seen |= {("fields", name) for name, _ in named}
            seen |= {("linked", name) for name in read["links"]}
            seen |= {("linked", "any")} if read["links"] else set()
            seen |= {("order", agent.order) for _, agent in named if agent.order}
            seen |= {("dates", agent.dated) for _, agent in named if agent.dated}
            if all(is_house(agent.name, house) for _, agent in named):
                seen.add(("detail", "only_the_house_itself"))
            if all(name == "publisher" for name, _ in named):
                seen.add(("detail", "only_a_publisher"))
            tops.update((house, wording) for wording in {a.wording for _, a in named})
            names[house] |= {agent.name for _, agent in named}
            ids[house] |= read["ids"]
            pool = examples[house, read["form"]]
            title = next(iter(texts(cho.get("title"))), "")
            pool.append(
                {
                    "form": read["form"],
                    "field": field,
                    "value": best.wording,
                    "title": title,
                    "id": record["id"],
                }
            )
            if len(pool) > 200:
                examples[house, read["form"]] = _keep_examples(pool, 4)
        counts.update((house, *key) for key in seen)
    best = {key: _keep_examples(pool, 4) for key, pool in examples.items()}
    return {
        "counts": counts,
        "tops": tops,
        "names": dict(names),
        "ids": dict(ids),
        "examples": best,
        "filled": filled,
    }


def _shared(sets: dict[str, set[str]]) -> tuple[dict[str, int], int]:
    """Count per house the entries that occur in another house, and all such entries."""
    houses = Counter(entry for entries in sets.values() for entry in entries if entry)
    shared = {entry for entry, number in houses.items() if number > 1}
    return {house: len(entries & shared) for house, entries in sets.items()}, len(
        shared
    )


def build() -> None:
    known = learn_words()
    counts, tops, filled = Counter(), Counter(), []
    names, ids, examples = defaultdict(set), defaultdict(set), defaultdict(list)
    for part in map_parts(partial(count_part, known=known)):
        counts.update(part["counts"])
        tops.update(part["tops"])
        filled += part["filled"]
        for merged, key in ((names, "names"), (ids, "ids")):
            for house, entries in part[key].items():
                merged[house] |= entries
        for key, pool in part["examples"].items():
            examples[key] += pool

    groups = defaultdict(lambda: defaultdict(dict))
    for (house, group, *key), number in sorted(counts.items()):
        groups[house][group][key[0] if key else ""] = number
    ranked = defaultdict(list)
    for (house, value), number in sorted(tops.items(), key=lambda i: (-i[1], i[0])):
        if len(ranked[house]) < 10:
            ranked[house].append([value, number])
    shared_ids, all_ids = _shared(ids)
    shared_names, all_names = _shared(names)
    folded = {
        house: {any_order(n) for n in entries} for house, entries in names.items()
    }
    shared_folded, all_folded = _shared(folded)

    houses = {}
    for house in sorted(groups, key=lambda name: (-groups[name]["n"][""], name)):
        group = groups[house]
        unknown = sorted(group["unknown_top"].items(), key=lambda item: -item[1])
        houses[house] = {
            "n": group["n"][""],
            **{
                state: group[state].get("", 0)
                for state in ("filled", "unknown", "aside", "empty")
            },
            "forms": group["forms"],
            "meanings": group["meanings"],
            "fields": group["fields"],
            "linked": group["linked"],
            "top": ranked[house],
            "examples": [
                example
                for form in RANK
                for example in _keep_examples(examples[house, form], 2)
            ],
            "detail": {
                "names": len(names[house]),
                "names_shared": shared_names.get(house, 0),
                "names_shared_in_any_order": shared_folded.get(house, 0),
                "authority_ids": len(ids[house]),
                "authority_ids_shared": shared_ids.get(house, 0),
                "life_dates": group["dates"],
                "order": group["order"],
                "unknown_top": unknown[:5],
                **group["detail"],
            },
        }
    result = {"question": "who", "forms": FORMS, "meanings": MEANINGS, "houses": houses}
    write(result, filled)
    print(f"{len(known.given):,} forenames, {len(filled):,} records name somebody")
    print(f"In two or more houses: {all_ids:,} authority ids, {all_names:,} names as")
    print(f"written, {all_folded:,} names when the order of the words is ignored")


if __name__ == "__main__":
    build()
