# ruff: noqa: RUF001 (the names keep the dashes of the export)
"""Short names and kinds of the houses, for the labels and the filter of site/houses.

The kind follows the name of the house alone and is a proposal of the project. A house
that keeps several kinds of holdings stands under the one its name states. The human
operator reviews the list before it is used outside the project.
"""

import re

MUSEUM, LIBRARY, OTHER = "museum", "library", "other"
KINDS = (
    (MUSEUM, "Museums", "Museen"),
    (LIBRARY, "Libraries and archives", "Bibliotheken und Archive"),
    (OTHER, "Others", "Andere"),
)

MUSEUM_WORDS = re.compile(
    r"muse(?:um|en|al)|denkmalhof|schatzkammer|wunderkammer|belvedere|albertina|haus der natur|inatura"
    r"|kunstsammlungen|landessammlungen|domquartier|oö landes-kultur|josephinum|kunst\.galerie"
    r"|die bachschmiede|heimathaus|walzengravieranstalt|ofenkachelmanufaktur|villa north|zentrum der urzeit",
    re.I,
)
LIBRARY_WORDS = re.compile(
    r"bibliothek|archiv|icarus|dokumentationszentrum|brenner-forum", re.I
)
# Names in which the words above point the wrong way.
FIXED = {
    "Archiv, Bibliothek und Sammlungen der Gesellschaft der Musikfreunde in Wien": LIBRARY,
    "Leogang, Bergbau- und Gotikmuseum": MUSEUM,
    "Niedernsill, Noriker Pferdemuseum und Mundartarchiv": MUSEUM,
    "Sigmund Freud Museum, Dokumentarchiv": MUSEUM,
    "Stadtmuseum und Stadtarchiv Pressbaum": MUSEUM,
    "Stickerei – Museum. Archiv. Kommunikation (S‑MAK)": MUSEUM,
    "Österreichisches Filmmuseum": MUSEUM,
}
SHORT = {
    "Archiv, Bibliothek und Sammlungen der Gesellschaft der Musikfreunde in Wien": "Gesellschaft der Musikfreunde",
    "Archiv Österreichischer Landschaftsarchitektur an der BOKU University": "Archiv Landschaftsarchitektur",
    "Austrian Centre for Digital Humanities": "ACDH",
    "Brenner-Forum – Unterstützungsverein des Forschungsinstituts Brenner-Archiv": "Brenner-Forum",
    "Die Hundertwasser Gemeinnützige Privatstiftung": "Hundertwasser Stiftung",
    "Institut für Sozialanthropologie | Österreichische Akademie der Wissenschaften": "Institut für Sozialanthropologie",
    "Internationale Gustav Mahler Gesellschaft": "Gustav Mahler Gesellschaft",
    "Jüdisches Museum der Stadt Wien GmbH": "Jüdisches Museum Wien",
    "Kunstsammlungen der Akademie der bildenden Künste Wien": "Akademie der bildenden Künste",
    "KZ-Gedenkstätte Mauthausen / Mauthausen Memorial": "Mauthausen Memorial",
    "MAK - Museum für angewandte Kunst, Wien": "MAK",
    "Naturhistorisches Museum Wien": "Naturhistorisches Museum",
    "Online-Archiv der Arbeiterzeitung": "Archiv der Arbeiterzeitung",
    "OÖ Landes-Kultur GmbH": "OÖ Landes-Kultur",
    "Sigmund Freud Museum, Dokumentarchiv": "Sigmund Freud Museum",
    "WIFAR - Wiener Filmarchiv der Arbeiterbewegung": "Filmarchiv der Arbeiterbewegung",
    "Wiener Konzerthausgesellschaft": "Wiener Konzerthaus",
    "Wienbibliothek im Rathaus": "Wienbibliothek",
    "Österreichische Galerie Belvedere": "Belvedere",
    "Österreichische Gesellschaft für Mittelalter- und Neuzeitarchäologie": "Gesellschaft für Mittelalterarchäologie",
    "Österreichische Nationalbibliothek": "Nationalbibliothek",
    "Österreichisches Archäologisches Institut, Österreichische Akademie der Wissenschaften": "Archäologisches Institut",
}


def kind_of(house: str) -> str:
    if house in FIXED:
        return FIXED[house]
    if MUSEUM_WORDS.search(house):
        return MUSEUM
    return LIBRARY if LIBRARY_WORDS.search(house) else OTHER
