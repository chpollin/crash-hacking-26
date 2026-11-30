"""Project cited person evidence from the nightly EDM export into the static build.

The flat site pipeline calls project_people() once per aligned raw record.
EDM Agent includes organizations, so a connection requires an explicit person
type or biographical evidence and a source-supplied authority URI. Ordinary
subject terms and unlinked catalogue names remain original values.
"""

from __future__ import annotations

import re
from functools import lru_cache

_FIELDS = ("creator", "contributor", "subject")
_PERSON_TYPES = frozenset(
    {
        "Person",
        "schema:Person",
        "http://schema.org/Person",
        "https://schema.org/Person",
        "DifferentiatedPerson",
    }
)
_AGENT_TYPES = frozenset({"Agent", "edm:Agent", "http://www.europeana.eu/schemas/edm/Agent"})
_NON_PERSON_TYPES = frozenset(
    {"Concept", "Place", "Organization", "Organisation", "schema:Organization", "CorporateBody", "skos:Concept"}
)
_PLACEHOLDERS = frozenset(
    {"anonym", "anonymous", "unbekannt", "unknown", "n. n.", "n.n.", "keine angabe", "ohne angabe", "-", "?"}
)
_GND = re.compile(r"https?://d-nb\.info/gnd/([0-9]+(?:[-][0-9X]|X)?)/?", re.I)
_WIKIDATA = re.compile(r"https?://(?:www\.)?wikidata\.org/entity/(Q[1-9][0-9]*)/?", re.I)
_BIRTH_DEATH = re.compile(r"\b[0-9]{4}\b")
_LIFESPAN = re.compile(r"\b[0-9]{4}\s*[-–—]\s*[0-9]{4}\b")


def _items(value: object) -> tuple | list:
    if value is None:
        return ()
    return value if isinstance(value, list) else (value,)


def _texts(value: object) -> list[str]:
    strings = []
    for item in _items(value):
        if isinstance(item, dict):
            item = item.get("@value")
        if isinstance(item, str) and item.strip():
            strings.append(item)
    return strings


def _id(value: dict) -> str | None:
    uri = value.get("id") or value.get("@id")
    return uri if isinstance(uri, str) else None


@lru_cache(maxsize=16384)
def _canonical(uri: str) -> str | None:
    if match := _GND.fullmatch(uri):
        return f"https://d-nb.info/gnd/{match[1].upper()}"
    if match := _WIKIDATA.fullmatch(uri):
        return f"http://www.wikidata.org/entity/{match[1].upper()}"
    return None


def _identity(entity: dict) -> tuple[str | None, str | None]:
    direct = _id(entity)
    if direct and (canonical := _canonical(direct)):
        return canonical, direct
    alternatives = {}
    for link in _items(entity.get("sameAs")):
        uri = _id(link) if isinstance(link, dict) else link
        if isinstance(uri, str) and (canonical := _canonical(uri)):
            alternatives.setdefault(canonical, uri)
    gnd = [uri for uri in alternatives if uri.startswith("https://d-nb.info/")]
    preferred = gnd or list(alternatives)
    if len(preferred) == 1:
        return preferred[0], alternatives[preferred[0]]
    return None, None


def _person(entity: dict, types: set[str]) -> bool:
    if types & _NON_PERSON_TYPES:
        return False
    if types & _PERSON_TYPES:
        return True
    if not types & _AGENT_TYPES:
        return False
    if any(
        _BIRTH_DEATH.search(text)
        for field in ("dateOfBirth", "dateOfDeath")
        for text in _texts(entity.get(field))
    ):
        return True
    return any(_LIFESPAN.search(text) for text in _texts(entity.get("biographicalInformation")))


def project_people(raw: dict) -> dict:
    """Keep record-local assertion, identity authority and review distinct."""
    cho = raw["content"]["aggregatedCHO"]
    object_id = raw["kp_id"]
    original = {}
    people = []
    example = None
    resolved = False
    for field in _FIELDS:
        for offset, value in enumerate(_items(cho.get(field))):
            entity = value if isinstance(value, dict) else {}
            uri = _id(entity)
            labels = _texts(value) or _texts(entity.get("prefLabel")) or _texts(entity.get("name"))
            if labels or uri:
                values = original.setdefault(field, [])
                values.extend(labels)
                if uri:
                    values.append(uri)
            types = set(_texts(entity.get("type") or entity.get("@type")))
            if not _person(entity, types):
                continue
            canonical, source_uri = _identity(entity)
            label = next((name for name in labels if name.strip().casefold() not in _PLACEHOLDERS), None)
            verbatim = label or uri
            if not verbatim:
                continue
            if example is None:
                example = {"sourceField": field, "value": verbatim}
            status = "asserted" if canonical else "unknown"
            people.append(
                {
                    "id": canonical,
                    "label": verbatim,
                    "role": field,
                    "status": "asserted",
                    "identityStatus": status,
                    "origin": "institution",
                    "review": False,
                    "ref": f"https://id.kulturpool.at/{object_id}/cho#{field}-{offset + 1}",
                    "sourceField": field,
                    "value": verbatim,
                    "producer": "rule:workspace-source-person-v1",
                    "identity": {
                        "uri": source_uri,
                        "origin": "institution" if source_uri else None,
                        "status": status,
                        "review": False,
                    },
                }
            )
            resolved |= canonical is not None
    return {
        "people": people,
        "originalFields": {field: list(dict.fromkeys(values)) for field, values in original.items()},
        "example": example,
        "resolved": resolved,
    }
