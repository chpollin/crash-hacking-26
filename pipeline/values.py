"""The one normaliser for the value shapes of the Kulturpool export.

Every EDM property in `content.aggregatedCHO` arrives in one of a few shapes,
and the shape varies by provider for the same property (profiled on S1 and S2,
2026-11-30):

- a plain string: `"Wien"`;
- a language literal: `{"@value": "Wien", "@language": "de"}`;
- an entity dict with `id`, `type` and `prefLabel`, where `prefLabel` is a
  list of plain strings (Belvedere) or of language literals (most others),
  and `exactMatch` / `sameAs` a string, a list of strings or a list of `{id}`;
- a single value instead of a list (`currentLocation`, `dataProvider`).

All stages read values only through these functions, so a new shape is
handled in one place. Authority URIs are canonicalised here too, because the
export spells GND, GeoNames and Wikidata in several ways
(`http://d-nb.info/gnd/…`, `http://www.geonames.org/2761367`,
`https://sws.geonames.org/2761369/`).
"""

from __future__ import annotations

import re

# Preferred label language: German first (the collections and GND are German),
# then "und" (undetermined, used by ARCHE), then a label without language.
LANGUAGE_ORDER = ("de", "und", None, "en")

GND_URI = re.compile(r"^https?://d-nb\.info/gnd/([0-9X-]+)/?$")
GEONAMES_URI = re.compile(r"^https?://(?:sws\.|www\.)?geonames\.org/(\d+)(?:/.*)?$")
WIKIDATA_URI = re.compile(r"^https?://(?:www\.)?wikidata\.org/(?:entity|wiki)/(Q\d+)$")


def as_list(value: object) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def literal(value: object) -> tuple[str, str | None] | None:
    """(text, language) of a plain string or language literal, else None."""
    if isinstance(value, str):
        return value, None
    if isinstance(value, dict) and isinstance(value.get("@value"), str):
        return value["@value"], value.get("@language")
    return None


def labels_of(entity: dict) -> list[tuple[str, str | None]]:
    """Every (label, language) of an entity's prefLabel, in delivered order."""
    out = []
    for item in as_list(entity.get("prefLabel")):
        lit = literal(item)
        if lit and lit[0].strip():
            out.append(lit)
    return out


def pref_label(entity: dict) -> tuple[str | None, str | None]:
    """The preferred (label, language) of an entity by LANGUAGE_ORDER."""
    labels = labels_of(entity)
    for wanted in LANGUAGE_ORDER:
        for text, lang in labels:
            if lang == wanted:
                return text, lang
    return labels[0] if labels else (None, None)


def text_of(value: object) -> tuple[str | None, str | None]:
    """(text, language) of any single value: literal or entity's pref label."""
    lit = literal(value)
    if lit:
        return lit
    if isinstance(value, dict):
        return pref_label(value)
    return None, None


def texts(value: object) -> list[str]:
    """Non-empty texts of a property value in delivered order."""
    out = []
    for item in as_list(value):
        text, _ = text_of(item)
        if text is not None and text.strip():
            out.append(text)
    return out


def uri_list(value: object) -> list[str]:
    """URIs of an `exactMatch`/`sameAs`/`id` value: string, list of strings or of {id}."""
    out = []
    for item in as_list(value):
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and isinstance(item.get("id"), str):
            out.append(item["id"])
    return out


def entity_uris(entity: dict) -> list[str]:
    """The entity's own id followed by its exactMatch and sameAs URIs, deduplicated."""
    seen, out = set(), []
    for uri in [
        *uri_list(entity.get("id")),
        *uri_list(entity.get("exactMatch")),
        *uri_list(entity.get("sameAs")),
    ]:
        if uri not in seen:
            seen.add(uri)
            out.append(uri)
    return out


def canonical_authority(uri: str) -> tuple[str, str, str] | None:
    """(authority, local id, canonical URI) for GND, GeoNames and Wikidata URIs.

    The canonical forms are those `schema/producers.py` accepts in sameAs and
    `prov:wasDerivedFrom`: `https://d-nb.info/gnd/<id>`,
    `https://sws.geonames.org/<id>/`, `http://www.wikidata.org/entity/Q<n>`.
    """
    if match := GND_URI.match(uri):
        return "gnd", match[1], f"https://d-nb.info/gnd/{match[1]}"
    if match := GEONAMES_URI.match(uri):
        return "geonames", match[1], f"https://sws.geonames.org/{match[1]}/"
    if match := WIKIDATA_URI.match(uri):
        return "wikidata", match[1], f"http://www.wikidata.org/entity/{match[1]}"
    return None


def resource_id(value: object) -> str | None:
    """The URL of a value the contract expects as a string.

    `isShownAt`, `isShownBy`, `object`, `hasService` and `isReferencedBy` arrive
    as a URL string, as a WebResource or Service dict with `id`, or as a list
    of either; every shape collapses to the first id string here.
    """
    for item in as_list(value):
        if isinstance(item, str) and item.strip():
            return item
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            return item["id"]
    return None


def provider_name(content: dict) -> str:
    """`dataProvider` as a string; it arrives as string or language literal."""
    text, _ = text_of(content.get("dataProvider"))
    return text or ""
