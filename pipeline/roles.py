"""Place roles and per-provider flags, kept in one table so the operator can change them.

The roles follow Kulturpool's own EDM definitions as read by the coordinator
(2026-11-30); the human operator has not fixed them yet, so every decision
here is data, not code, and changing a provider's role is a one-line edit.

- `dcterms:spatial` is the depicted or subject place -> `kp:depictedPlace`,
  rule `rule:kp-spatial-depicted`.
- `edm:currentLocation` is where the object is kept -> `kp:currentPlace`,
  rule `rule:kp-currentlocation-current`. It mostly names the holding
  institution or a shelfmark, so the measurements count it apart.
- `dcterms:coverage` -> `kp:place` (role unassigned), rule `rule:kp-coverage-place`.
- An EDM subject concept that GND types as a place -> `kp:depictedPlace`,
  rule `rule:kp-subject-depicted` (Graz Museum names its depicted streets there).

Providers whose `spatial` is the publication place (Wienbibliothek, decided
2026-11-30 in knowledge/plan.md) get `kp:publicationPlace`, rule
`rule:provider-spatial-publication` (SPATIAL_PUBLICATION). Providers whose
`spatial` evidently states something else again (exhibition venue, concert
place) get `kp:place`, rule `rule:provider-spatial-unassigned`
(SPATIAL_UNASSIGNED). Both tables carry the evidence from S1/S2
(knowledge/data.md, Place).
The Akademie states the role in a label prefix, which LABEL_PREFIX_ROLES reads
(rule `rule:label-prefix-role`); the English duplicate of each prefixed label
is dropped when the German one is present.
"""

from __future__ import annotations

SPATIAL_DEFAULT = ("kp:depictedPlace", "rule:kp-spatial-depicted")
SPATIAL_UNASSIGNED_ROLE = ("kp:place", "rule:provider-spatial-unassigned")
SPATIAL_PUBLICATION_ROLE = ("kp:publicationPlace", "rule:provider-spatial-publication")
CURRENT_ROLE = ("kp:currentPlace", "rule:kp-currentlocation-current")
COVERAGE_ROLE = ("kp:place", "rule:kp-coverage-place")
SUBJECT_ROLE = ("kp:depictedPlace", "rule:kp-subject-depicted")
PREFIX_RULE = "rule:label-prefix-role"

# Provider slug -> why its spatial is the publication place (knowledge/plan.md,
# decision of 2026-11-30: kp:publicationPlace, a switchable layer in the cube).
SPATIAL_PUBLICATION = {
    "wienbibliothek-im-rathaus": "place of writing or printing; 'o.O.' and '[S.l.]' are imprint conventions",
    "franziskanerkloster-graz": "printing place of early prints and choir books (Venedig, Muenchen, Ljubljana)",
}
# Provider slug -> why its spatial is neither depicted nor publication place.
SPATIAL_UNASSIGNED = {
    "oesterreichische-galerie-belvedere": "exhibition venues of the library's catalogues (Galerie Miethke, Kunstsalon Pisko)",
    "kuenstlerhaus-archiv-wien": "exhibition venues ('Wien, Kuenstlerhaus')",
    "internationale-gustav-mahler-gesellschaft": "concert places of the programmes",
    "volkskundemuseum-wien": "mixes publishing places of devotional prints (Wien, Augsburg, Einsiedeln) with depicted places",
    "fahrradmuseum-ybbs": "manufacturing place of the bicycle ('Deutschland' for an NSU bicycle)",
}

# Provider slug -> why its spatial mixes printing and depicted places. The
# placement stays as it is; the build summary counts records placed by a
# printer-like place, that is a spatial value the record title does not name
# ("Wien" on "Andachtsbild: Karnabrunn (Niederösterreich)", S2).
SPATIAL_PRINTER_MIXED = {
    "volkskundemuseum-wien": "devotional prints name the printing place (Wien, Augsburg, Einsiedeln) in spatial",
}

# Label prefix -> predicate; the Akademie states the role in each label.
LABEL_PREFIX_ROLES = {
    "Dargestellter Ort": "kp:depictedPlace",
    "Herstellungsort": "kp:creationPlace",
    "depicted site": "kp:depictedPlace",
    "place of manufacture": "kp:creationPlace",
}
ENGLISH_PREFIXES = frozenset({"depicted site", "place of manufacture"})

# Provider slug -> why a creation field that repeats `temporal` exactly names the
# depicted time, not the creation (S2: WIFAR "Stephansdom - Riesentor" date 1800,
# "Portrait" created "nach 1766"). Salzburg Museum and Keltenmuseum Hallein also
# repeat their date in temporal, for every record ("Notgeldschein ... 1920"), and
# there the date is the creation date, so they are not listed.
TEMPORAL_DUPLICATE_DEPICTED = {
    "wifar-wiener-filmarchiv-der-arbeiterbewegung": "film archive: the date of a still names the time of what it shows",
}

# Provider slug -> what its creation date field states instead of a creation date.
DATE_SEMANTICS = {
    "ooe-landes-kultur-gmbh": "collecting date of the specimen (ZOBODAT), not a creation date",
}


def spatial_role(provider_slug: str, prefix: str | None) -> tuple[str, str]:
    """(predicate, rule) of one spatial value of a provider."""
    if prefix in LABEL_PREFIX_ROLES:
        return LABEL_PREFIX_ROLES[prefix], PREFIX_RULE
    if provider_slug in SPATIAL_PUBLICATION:
        return SPATIAL_PUBLICATION_ROLE
    if provider_slug in SPATIAL_UNASSIGNED:
        return SPATIAL_UNASSIGNED_ROLE
    return SPATIAL_DEFAULT


def role_of(field: str, provider_slug: str, prefix: str | None = None) -> tuple[str, str]:
    """(predicate, rule) of a place value by its source field."""
    if field == "spatial":
        return spatial_role(provider_slug, prefix)
    if field == "currentLocation":
        return CURRENT_ROLE
    if field == "coverage":
        return COVERAGE_ROLE
    if field == "subject":
        return SUBJECT_ROLE
    raise ValueError(f"No place role for field {field!r}")
