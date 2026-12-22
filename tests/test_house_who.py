"""Values copied from the Kulturpool export, house by house."""

import pytest

from analysis.house_who import (
    Words,
    any_order,
    authority_ids,
    is_house,
    name_order,
    read_record,
    read_text,
    read_value,
    split_role,
)

GIVEN = {
    "Robert",
    "Hans",
    "Egon",
    "Thomas",
    "Stefan",
    "Anton",
    "Lucius",
    "Johann",
    "Rudolf",
}
KNOWN = Words(frozenset(GIVEN), frozenset({"Wien", "Salzburg"}))


def agent(text, imprint=False):
    return read_text(text, imprint, KNOWN)


@pytest.mark.parametrize(
    ("name", "order"),
    [
        ("Zweig, Stefan", "inverted"),
        ("Krisai Robert", "inverted"),
        ("Metlesics Hans [Johann] Rudolf", "inverted"),
        ("Pohl,J.B.E.", "inverted"),
        ("Vitek E.", "inverted"),
        ("Dauphin,G. & Chacón,I.", "inverted"),
        ("Martinet, L .....", "inverted"),
        ("Kremer von Auenrode, Lodvina", "inverted"),
        ("Jäkkle, Kellner des Richters Aut", "direct"),
        ("Egon Schiele", "direct"),
        ("Zaunrith, Salzburg", "direct"),
        ("Johann, Abt von Wilten", "direct"),
        ("Farbwerke Vormals Meister, Lucius und Brüning", "direct"),
        ("Braun Aktiengesellschaft", "direct"),
        ("Ludovicus XIV. rex Franciae", "direct"),
    ],
)
def test_surname_first_is_told_from_towns_titles_and_firms(name, order):
    assert name_order(name, KNOWN) == order


def test_an_unlearned_word_behind_a_comma_is_a_town_in_an_imprint_only():
    assert name_order("Koch, Marsilius", KNOWN) == "inverted"
    assert name_order("Hager, Goettingae", KNOWN, imprint=True) == "direct"


def test_a_role_is_cut_from_the_name():
    name, role = split_role("Joseph Danhauser (Entwurf: Wien, 1814-1829)")
    assert name == "Joseph Danhauser"
    assert role
    assert split_role("Louis Schopper (Leipzig)") == ("Louis Schopper (Leipzig)", "")


def test_small_houses_write_the_role_without_brackets():
    assert agent("Robert (1841\u20131912), deutscher Komponist Lehmann").role
    assert agent("Maler Nr. 73 Franz Lehrerbecher 1783-1812").role
    assert not agent("Oberlehrer Eustachius Pimmer").role


def test_a_name_before_a_bracketed_role_is_written_as_spoken():
    assert agent("Rose Reinhold (Entwurf)").form == "direct"
    assert agent("Trattner, Johann Thomas (Druck und Verlag)").form == "inverted"


def test_dates_behind_a_role_date_the_making_not_the_person():
    assert agent("Joseph Danhauser (Entwurf: Wien, 1814-1829)").form == "direct"
    assert agent("Dr. Josef Brettauer (1835-1905)").form == "dated"


@pytest.mark.parametrize(
    "text",
    [
        "Anonym",
        "anonym",
        "UNBEKANNT (Person)",
        "Unbekannter Künstler",
        "Anonymous collector",
        "unclear & unclear",
        "KEIN EINTRAG",
        "sine collectore",
        "Anonym (Ausführung: 4. Viertel 19. Jahrhundert)",
    ],
)
def test_values_that_state_absence_are_unknown(text):
    assert agent(text).state == "unknown"


def test_imprints_have_their_own_words_for_absence():
    assert agent("[Verlag nicht ermittelbar], Milano", imprint=True).state == "unknown"
    assert agent("[S.l.], Mannheim", imprint=True).state == "unknown"


def test_a_name_behind_anonym_wins():
    assert agent("Anonym [Eliza Haywood]").state == "named"
    assert agent("Anonym [Eliza Haywood]").form == "direct"


@pytest.mark.parametrize(
    "text",
    [
        "Venezianisch",
        "Monogrammist(unbestimmt)",
        "Werkstatt von: Martin Schongauer",
        "verschiedene",
        "Caravaggist",
    ],
)
def test_a_description_is_a_form_of_its_own(text):
    assert agent(text).form == "standin"


def test_self_published_names_nobody():
    assert agent("Selbstverl. d. Verf., Wien", imprint=True).form == "standin"
    named = agent("Selbstverl. des Vereins für Volkskunde", imprint=True)
    assert named.form == "direct"
    assert named.role


def test_a_number_without_a_name():
    assert agent("ContactID: 4886").form == "key"


@pytest.mark.parametrize(
    "text",
    [
        "REFLORA provisional entry",
        "Urnenfelderkultur",
        "Przeworsk-Kultur",
        "1683-1687 (Neubau)",
        "Otto Prutscher (Empfänger: Wien, 1944)",
        "(Herstellung: vor 1864)",
    ],
)
def test_values_that_name_no_maker_are_aside(text):
    assert agent(text).state == "aside"


def entity(name, **more):
    return {"id": "x", "type": "Agent", "prefLabel": [name]} | more


def read(value):
    return read_value(value, False, KNOWN)[0]


def test_the_entity_adds_dates_and_role():
    author = {"@value": "Author", "@language": "en"}
    schwab = read(
        entity("Schwab, Gustav", date=["1792-1850"], professionOrOccupation=[author])
    )
    assert (schwab.form, schwab.role) == ("dated", True)
    vague = {"@value": "Contributor", "@language": "en"}
    assert not read(entity("Isler, Meyer", professionOrOccupation=[vague])).role
    photographer = [{"@value": "Fotograf", "@language": "de"}]
    assert read(entity("Friedrich Achleitner", altLabel=photographer)).role


def test_a_dedicatee_is_aside_and_an_empty_date_is_no_date():
    dedicatee = {"@value": "Dedicatee", "@language": "en"}
    assert read(entity("Albert", professionOrOccupation=[dedicatee])).state == "aside"
    assert read(entity("Johann Hodes", begin="", end="")).form == "direct"


def test_an_id_without_label_is_read_as_a_name():
    assert read({"id": "Anonym", "type": "Agent"}).state == "unknown"
    assert read({"id": "CornelisGallederÄltere"}).form == "direct"
    assert read({"id": "https://d-nb.info/gnd/118639242"}).form == "key"


def test_meaning_prefers_wording_then_field_then_open():
    mak = {"contributor": ["Dagobert Peche (Entwurf: Wien, um 1919)"]}
    assert read_record(mak, KNOWN)["meaning"] == "wording"
    assert read_record({"creator": ["Krisai Robert"]}, KNOWN)["meaning"] == "field"
    assert read_record({"contributor": ["Rudolf Pöch"]}, KNOWN)["meaning"] == "open"


def test_a_record_counts_at_its_most_specific_form():
    ender = {"creator": ["Thomas Ender", entity("Ender, Thomas")]}
    assert read_record(ender, KNOWN)["form"] == "inverted"


def test_one_name_beside_anonym_fills_the_record():
    mixed = {
        "contributor": [
            "Anonym (Entwurf)",
            "Franz Gottstein (Manufaktur: Gutenbrunn <Zwettl>, um 1810)",
        ]
    }
    assert read_record(mixed, KNOWN)["state"] == "filled"
    assert read_record({"creator": ["anonym"]}, KNOWN)["state"] == "unknown"
    assert read_record({"subject": ["Zweig, Stefan"]}, KNOWN)["state"] == "empty"


def test_ids_and_names_meet_across_spellings():
    old = list(authority_ids({"id": "http://d-nb.info/gnd/118637479"}))
    assert old == list(authority_ids({"id": "https://d-nb.info/gnd/118637479"}))
    assert any_order("Ender, Thomas") == any_order("Thomas Ender")


def test_a_house_that_names_itself():
    assert is_house("eSeL.at", "eSel.at")
    assert is_house(
        "Österreichische Galerie Belvedere, Wien", "Österreichische Galerie Belvedere"
    )
    assert not is_house("Egon Schiele", "eSel.at")
