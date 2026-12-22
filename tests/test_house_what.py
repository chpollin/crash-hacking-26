"""Type values copied from the export of 8 December 2026."""

import pytest

from analysis.house_what import form_of, substitute, wordings


def literal(language: str, value: str) -> dict:
    return {"@language": language, "@value": value}


@pytest.mark.parametrize(
    ("wording", "form"),
    [
        ("Brief", "kind"),
        ("Klebebandseite", "kind"),
        ("1 Käfer + Etiketten", "kind"),
        ("Sonstiges / Ring", "kind"),
        ("Preserved Specimen", "group"),
        ("Druckgrafik (DG)", "group"),
        ("<Dokumentengattungen für Musik>", "group"),
        ("[Druckgrafik?]", "group"),
        ("Damenkleidung", "group"),
        ("chirurgische Gerätschaften", "group"),
        ("Bildung Wohnbauten", "group"),
        ("schwarz-weiß", "feature"),
        ("gebrannt, Glasurbrand (Keramik)", "feature"),
        ("Diapositivverfahren schwarz-weiß", "feature"),
        ("Malerei", "feature"),
        ("Ill., graph. Darst.", "feature"),
        ("2 Ill. (Kupferst.)", "feature"),
        ("exhibition openings", "topic"),
        ("performances (creative events)", "topic"),
        ("Landschaft mit Personen", "topic"),
        ("Winteraufnahme", "topic"),
        ("Mode <Motiv>", "topic"),
        ("Geschichte des Ortes und Umgebung", "topic"),
        ("Bildung Gesundheit und Soziales", "topic"),
        ("Museumsobjekt", "generic"),
        ("AP 2016/17", "generic"),
        ("KEDI", "generic"),
        ("Unbestimmbares Objekt", "unknown"),
    ],
)
def test_each_form_reads_its_wordings(wording, form):
    assert form_of(wording) == form


@pytest.mark.parametrize(
    ("wording", "form"),
    [
        # "-kunde" marks a field of knowledge, but not in a charter.
        ("Urkunde", "kind"),
        ("Volksmedizin allgemein (volksmedizinische Heilkunde)", "topic"),
        # "-aufnahme" says what a photograph shows, but not in a cloud chamber.
        ("Nebelkammeraufnahme", "kind"),
        # The activity is a technique, the motif is not, and the work is a kind.
        ("Buchmalerei", "feature"),
        ("Landschaftsmalerei", "topic"),
        ("Buchmalerei (visuelles Werk)", "kind"),
        ("Glas <Gefäß>", "kind"),
        ("Glas", "feature"),
        # Parts of one word are not the word.
        ("Figurenuhren", "kind"),
        ("Denkmalmodell", "kind"),
        ("Glasnegativ, schwarz-weiß", "kind"),
        ("Gebetszettel", "kind"),
    ],
)
def test_words_that_look_like_another_form(wording, form):
    assert form_of(wording) == form


def test_a_term_in_several_languages_counts_in_german():
    assert wordings(
        [
            literal("de", "Färbeschablone"),
            literal("ja", "型紙"),
            literal("en", "stencil"),
        ]
    ) == ["Färbeschablone"]
    # Universität Wien repeats each language without a tag.
    repeated = [literal("de", "Brief"), literal("it", "Lettera"), "Brief", "Lettera"]
    assert wordings(repeated) == ["Brief"]


def test_a_linked_concept_gives_one_label():
    photo = {
        "id": "http://vocab.getty.edu/aat/300046300",
        "prefLabel": [
            literal("nl", "foto's"),
            literal("en", "photographs"),
            literal("de", "Foto"),
        ],
    }
    assert wordings([photo]) == ["Foto"]
    # eSel.at links a concept that comes with a Dutch label only.
    assert wordings([{"prefLabel": [literal("nl", "discussies")]}]) == ["discussies"]
    assert wordings(
        [{"id": "https://d-nb.info/gnd/4008570-3", "prefLabel": ["Buch"]}]
    ) == ["Buch"]


@pytest.mark.parametrize("value", [None, [""], ["|"], [{"id": "sasa"}]])
def test_a_field_without_a_word_is_no_answer(value):
    """Mahler Gesellschaft, Konzerthaus and Filmarchiv Austria fill the field without a wording."""
    assert wordings(value) == []


def test_another_field_stands_in_only_where_it_names_a_kind():
    assert substitute("WIFAR", {"medium": ["Glasdia", "schwarz weiss"]}) == "medium"
    assert substitute("Brenner-Forum", {"extent": ["1 Fotoplatte, Glas"]}) == "extent"
    assert (
        substitute(
            "Landessammlungen Niederösterreich",
            {"medium": ["Bronze"], "extent": ["6 x 9 cm"]},
        )
        is None
    )


def test_the_subject_stands_in_only_in_named_houses():
    assert (
        substitute("Mariendom Linz", {"subject": [literal("de", "Zeichnung")]})
        == "subject"
    )
    assert substitute("Wien Museum", {"subject": [literal("de", "Zeichnung")]}) is None
