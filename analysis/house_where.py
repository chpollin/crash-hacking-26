"""Ask every house: which place does the record connect with the object?

The place comes from `spatial`, from `coverage` where its value is no date, and from the
labels of makers at the MAK, "Josef Hoffmann (Entwurf: Wien, 1931)" (house_records.maker_roles).
`currentLocation` states where the object is kept today, so a record that has nothing
else counts as `aside`. Places in titles, subjects and descriptions do not count.

Data flow: data/house-records/*.jsonl, one pass over all parts that groups the records
of a house by their place values, then one classification of every distinct value,
then data/house-fields/where.json and where.ids through house_records.write.

The form of a value comes from its wording alone. No authority file is asked, so a bare
name that no list below knows counts as a town or village. Names that are regions,
countries or buildings without saying so were read from the frequent values of the
export and entered in REGIONS, AREAS and SPOTS. Five houses need a reading of their own,
because their values follow no other house: the Naturhistorisches Museum Wien
(find spots of specimens, `_natural_history`), eSel.at (event venues), the Vorarlberger
Landesbibliothek (chains without a separator) and two houses with names copied from
medieval sources (CHARTERS).

Who says what the place means: neither `spatial` nor `coverage` fixes the role. EDM
defines `spatial` as the place an object depicts or treats, and the houses use it for
places of printing, making, finding, writing and exhibiting as well (knowledge/data.md,
Fields read against their EDM meaning). So `field` stays at zero by decision, `wording`
needs a role in the value (ROLE_WORDING) or at the maker, and everything else is `open`.

Usage: python -X utf8 -m analysis.house_where
"""

import html
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import cache, lru_cache, partial
from pathlib import Path

from analysis import eda
from analysis.case_catalogue import COVERAGE_NOT_PLACE, coverage_is_date
from analysis.house_records import (
    items,
    maker_roles,
    map_parts,
    read_part,
    texts,
    vocabularies,
    write,
)
from pipeline import places
from pipeline._common import slugify
from pipeline.values import canonical_authority

FORMS = [
    {
        "key": "spot",
        "en": "Exact spot",
        "de": "Genaue Stelle",
        "rule": "address, street, building, venue, site, grave, find spot described in words, or coordinates",
    },
    {
        "key": "town",
        "en": "Town or village",
        "de": "Stadt oder Dorf",
        "rule": "town, village or a part of it such as a city district; also every bare name no list knows",
    },
    {
        "key": "region",
        "en": "Region or landscape",
        "de": "Region oder Landschaft",
        "rule": "federal state, province, district, diocese, landscape, island, mountain, river or lake",
    },
    {
        "key": "area",
        "en": "Country or larger",
        "de": "Land oder größer",
        "rule": "present or past state, group of countries, continent, ocean, language area",
    },
    {
        "key": "other",
        "en": "Other wording",
        "de": "Andere Angabe",
        "rule": "names in charters that no other house uses, online events, notes and values that name no place",
    },
]
MEANINGS = [
    {
        "key": "field",
        "en": "Named by the field",
        "de": "Vom Feld benannt",
        "rule": "never: neither spatial nor coverage fixes what the place has to do with the object",
    },
    {
        "key": "wording",
        "en": "Named in the wording",
        "de": "Im Wortlaut benannt",
        "rule": "the value names the role, as in 'Herstellungsort: Wien' or 'cultivated in Hortus Schoenbrunnensis', or the label of a maker does, as in '(Entwurf: Wien, 1931)'",
    },
    {
        "key": "open",
        "en": "Open",
        "de": "Offen",
        "rule": "a place without a role in spatial or coverage",
    },
]
RANK = {form["key"]: rank for rank, form in enumerate(FORMS)}

NATURAL_HISTORY = "Naturhistorisches Museum Wien"
VENUES = "eSel.at"
CHARTERS = frozenset({"ICARUS", "Augustiner Chorherrenstift Vorau"})
ALPINE_VIEWS = "Vorarlberger Landesbibliothek"


def _names(block: str) -> frozenset[str]:
    return frozenset(
        name.strip() for name in block.replace("\n", ",").split(",") if name.strip()
    )


# Bare names of states, continents, oceans and language areas, in the languages delivered.
AREAS = (
    places.COUNTRIES
    | eda.COUNTRIES - {"Vereinigte", "Staaten"}
    | _names("""
    Oesterreich, Osterreich, Republik Österreich, Republic of Austria, Ganz Österreich, Kaisertum Österreich
    Österreich-Ungarn, Habsburgermonarchie, Austrien, AUT, AUSTRIA, UNKNOWN COUNTRY, Austria-Hungary
    Bundesrepublik Deutschland, Deutschland (Bundesrepublik), Deutschland (DDR), Deutsches Reich, Deutscher Bund
    deutschen Lande, deutschen Landen, Heiliges Römisches Reich, Römisches Reich, Byzanz, Byzantinisches Reich
    Osmanisches Reich, Fränkisches Reich, Langobardenreich, Königreich Neapel, Königreich Sardinien, Kirchenstaat
    Königreich Jerusalem, Kaiserreich Trapezunt, Republik Ragusa, Spanische Niederlande, Österreichische Niederlande
    Zisalpinische Republik, Preußen, Lettland, Litauen, Estland, Livland, Weißrussland, Belarus, Moldawien, Georgien
    Armenien, Aserbaidschan, Kasachstan, Usbekistan, Usbekistan, Turkmenistan, Tadschikistan, Kirgisistan
    Jugoslawien, Bosnien und Herzegowina, Bosnien-Herzegowina, Montenegro, Kosovo, Mazedonien, Nordmazedonien
    Makedonien, Irland, Island, Malta, Zypern, Monaco, Andorra, San Marino, Vatikanstadt, Liechtenstein, Luxemburg
    Iran, Persien, Irak, Jemen, Yemen, Saudi-Arabien, Oman, Libanon, Jordanien, Kuwait, Afghanistan, Pakistan
    Bangladesch, Sri Lanka, Ceylon, Nepal, Bhutan, Birma, Myanmar, Thailand, Siam, Vietnam, Kambodscha, Laos
    Malaysia, Singapur, Indonesien, Philippinen, Korea, Südkorea, Nordkorea, Taiwan, Mongolei, Volksrepublik China
    Marokko, Algerien, Tunesien, Libyen, Sudan, Äthiopien, Abessinien, Eritrea, Somalia, Kenia, Uganda, Tansania
    Kongo, Kamerun, Nigeria, Ghana, Senegal, Gambia, Guinea, Liberia, Angola, Mosambik, Namibia, Südafrika
    Simbabwe, Madagaskar, Mauritius, Peru, Chile, Bolivien, Ecuador, Kolumbien, Venezuela, Paraguay, Uruguay
    Suriname, Surinam, Guayana, Guyana, Guatemala, Honduras, El Salvador, Nicaragua, Costa Rica, Panama, Kuba, Haiti
    Jamaika, Barbados, Neuseeland, Fidschi, Salomonen, Tschechoslowakei, Sowjetunion, UdSSR, Nubien, Karthago
    United Kingdom, United States, United States of America, U.S.A., The Netherlands, Netherlands, Belgium, Denmark
    Sweden, Norway, Finland, Iceland, Ireland, Romania, Bulgaria, Slovenia, Croatia, Serbia, Slovakia, Czech Republic
    Czechia, Lithuania, Latvia, Estonia, Turkmenia, Morocco, Algeria, Libya, Ethiopia, Kenya, Tanzania, Cameroon
    South Africa, Madagascar, Thailand, Philippines, Indonesia, New Zealand, Cuba, Colombia, Bolivia, Argentina
    Brasil, Canada, Iraq, Lebanon, Cyprus, Türkiye, Palestine, México, Vereinigtes Königreich, Großbritannien
    Europa, Asien, Afrika, Amerika, Nordamerika, Südamerika, Australasia, Kleinasien, Balkan, Alpen
    Mitteleuropa, Osteuropa, Westeuropa, Nordeuropa, Südeuropa, Südosteuropa, Europe, Africa, America, Eurasien
    Lateinamerika, Mittelamerika, Nordafrika, Westafrika, Ostafrika, Zentralafrika, North America, South America
    Ostasien, Südostasien, Zentralasien, Naher Osten, Mittlerer Osten, Ferner Osten, Orient, Levante, Ozeanien
    Westindien, Ostindien, West India, Antarktis, Arktis, Skandinavien, Nordische Staaten, Alpenländer, Donauländer
    Kaukasusländer, Tropen, Mond, Erde, Welt, World, World Ocean, Mittelmeerraum, Mittelmeergebiet, Ostseeraum
    Baltikum, Maghreb, Barbareskenstaaten, Donaufürstentümer, Pazifischer Raum, Polynesien, Mikronesien, Melanesien
    Neuspanien, Neufrankreich, Gallien, Germanien, Pannonien, Dakien, Numidien, Babylonien, Assyrien, Arabien
    Deutsches Sprachgebiet, Deutschsprachiger Raum, Französisches Sprachgebiet, Italienisches Sprachgebiet
    Mediterranean Sea, Atlantic Ocean, North Atlantic Ocean, South Atlantic Ocean, Pacific Ocean, Indian Ocean
    Pazifischer Ozean, Atlantischer Ozean, Indischer Ozean, Nordpolarmeer, Weltmeere, Mittelmeer
    Magyarország, Französisch-Guayana, French Guiana, Nubia, Greenland, Grönland, Kalaallit Nunaat (Grönland), Salomon Islands, Solomon Islands, Tonga Islands
    Zentralrussland, Alpenraum, Polargebiete, Mitteldeutschland, deutschen Ländern, deutschen Länder
    Heiligen Römischen Reich, Russische Föderation, Russian Federation, Tschechische Republik, Slowakische Republik, Böhmische Länder
    """)
)
# Bare names of what lies between a town and a state, and of landscapes, islands, mountains and waters.
REGIONS = (places.REGIONS | eda.REGIONS) - AREAS - {"Baden"} | _names("""
    Lombardo-Venetien, Österreichisch-Schlesien, Innerösterreich, Vorderösterreich, Militärgrenze, Küstenland
    Osttirol, Nordtirol, Trentino, Trentino-Südtirol, Trentino-Alto Adige, Friuli- Venezia Giulia, Friaul, Unterkrain
    Görz und Gradisca, Illyrien, Land Salzburg, Ausseerland, Wienerwald, Marchfeld, Wiener Becken, Dunkelsteinerwald
    Hausruckviertel, Mostviertel, Industrieviertel, Traunviertel, Flachgau, Ennstal, Gröden, Judikarien, Engadin
    Nördliche Kalkalpen, Neogene Becken, Wien-Umgebung, Graz-Umgebung, Eisenstadt-Umgebung, Innsbruck-Land
    Südoststeiermark, Hartberg-Fürstenfeld, Bruck-Mürzzuschlag, Salzburg-Umgebung, Linz-Land, Wels-Land
    Carinthia, Styria, Lower Austria, Upper Austria, Bavaria, Saxony, Silesia, Galicia, Galicien, Westgalizien
    Oberschlesien, Niederschlesien, Zips, Banat, Wojwodina, Slawonien, Sirmien, Batschka, Walachei, Moldau
    Bessarabien, Podolien, Wolynien, Wolhynien, Kleinpolen, Ostgalizien, Krim, Bosnien, Herzegowina, Rumelien
    Attika, Peloponnes, Thessalien, Arkadien, Anatolien, Mesopotamien, Rätien, Etrurien, Sarmatien, Hessen
    Baden-Württemberg, Niedersachsen, Rheinland-Pfalz, Schleswig-Holstein, Brandenburg, Mecklenburg, Pfalz, Franken
    Schwaben, Rheinland, Rheinprovinz, Lausitz, Oberlausitz, Niederlausitz, Vogtland, Ostfriesland, Friesland
    Holstein, Schleswig, Westpreußen, Kurland, Hohenzollern, Hohenzollern-Hechingen, Hohenzollern-Sigmaringen
    Hessen-Kassel, Hessen-Darmstadt, Hessen-Nassau, Sachsen-Altenburg, Sachsen-Gotha, Sachsen-Weimar-Eisenach
    Mecklenburg-Schwerin, Mecklenburg-Strelitz, Anhalt, Anhalt-Bernburg, Nordgau, Wetterau, Breisgau, Eifel, Harz
    Schwarzwald, Vogesen, Allgäu, Dithmarschen, Bergisches Land, Süddeutschland, Norddeutschland, Oberitalien
    Süditalien, Mittelitalien, Norditalien, Süddeutscher Raum, Nordfrankreich, Südfrankreich, Niederbayern, Oberbayern
    Elsass-Lothringen, Wallis, Waadt, Graubünden, Aargau, Thurgau, Tessin, Appenzell, Toggenburg, Waldstätte
    Bretagne, Normandie, Provence, Burgund, Savoyen, Champagne, Languedoc, Picardie, Artois, Poitou, Gascogne
    Dauphiné, Auvergne, Franche-Comté, Touraine, Limousin, Aquitanien, Guyenne, Béarn, Anjou, Berry, Hennegau
    Ostflandern, Seeland, Piemont, Ligurien, Latium, Lazio, Umbrien, Marken, Abruzzen, Apulien, Kalabrien, Kampanien
    Romagna, Marche, Polesine, Veltlin, Sizilien, Sardinien, Korsika, Elba, Capri, Monferrato, Euganeen
    Katalonien, Kastilien, Aragonien, Navarra, Andalusien, Galicien, Baskenland, Iberische Halbinsel, Balearen, Mallorca
    Wales, Kent, Lancashire, Highlands, Hebriden, Cornwall, Lappland, Spitzbergen, Färöer, Kamtschatka, Sachalin
    Ural, Altai, Altai., Tibet, Turkestan, Transoxanien, Kurdistan, Sinai, Pandschab, Bengalen, Mysore, Goa, Java
    Sumatra, Borneo, Celebes, Molukken, Sundainseln, Neuguinea, New Guinea, Tahiti, Hawaii, Kanarische Inseln
    Madeira, Azoren, Kreta, Rhodos, Korfu, Ionische Inseln, Ägäische Inseln, Helgoland, Rügen, Antillen, Karibik
    Kap der Guten Hoffnung, Kapprovinz, Transvaal, Natal, Sahara, Kordofan, Patagonien, Alaska, Kalifornien, Texas
    California, Florida, Virginia, Massachusetts, Pennsylvania, Louisiana, Nebraska, Neuengland, New South Wales
    Minas Gerais, Paraná, Hadhramaut, Habsburgische Erblande, Sankt Helena, Réunion
    Raxalpe, Rax, Schneeberg, Ötscher, Hochschwab, Dachstein, Großglockner, Traunstein, Hohe Wand, Gaisberg, Untersberg
    Kahlenberg, Leopoldsberg, Karpaten, Tatra, Hohe Tatra, Pyrenäen, Dolomiten, Himalaja, Apennin, Vesuv, Vesuvius
    Ätna, Mont Blanc, Ostalpen, Westalpen, Meeralpen, Zillertaler Alpen, Walliser Alpen, Bayerische Alpen
    Rätische Alpen, Böhmerwald, Semmering, Arlberg, Brenner, Athos, Weißer Berg
    Donau, Danubium, Danubii, Rhein, Nil, Elbe, Po, Theiß, Save, Drau, Mur, Inn, Enns (Fluss), Mosel, Tiber, Tauber
    Eder, Brenta, Ruhr, Triesting, Reno, Adria, Ägäis, Bosporus, Sueskanal, Donaukanal, Neusiedlersee, Bodensee, Gardasee
    Comer See, Wolfgangsee, Traunsee, Gründlsee, Königssee, Rotes Meer, Red Sea, Schwarzes Meer, Ostsee, Nordsee
    Adriatisches Meer, Kaspisches Meer, Adriaküste, Cote d'Azur, Corniche d'Or, Nordwestpassage, Nordostpassage, Nordpol
    Lunzer Schichten, Judikarien, Mährische Slowakei, Valašsko, Sudeten, Egerland, Sudetenländer, Puszta
    Rheintal, Pustertal, Vinschgau, Vintschgau, Eisacktal, Zillertal, Ötztal, Stubaital, Montafon, Bregenzerwald
    Gasteiner Tal, Jauntal, Donautal, Moseltal, Elbtal, Oberinntal, Oberengadin, Passeiertal, Fassatal, Ahrntal
    Gailtal, Lesachtal, Ybbstal, Thayatal, Kremstal, Kanaltal, Sarntal, Fersental, Maltatal, Erlauftal, Tuxertal
    Salzatal, Villgratental, Paznauntal, Mississippital, Brixental, Pfalz-Neuburg, Untersteiermark, Strudengau
    Attergau, Westfriesland, Ravensberger Land, Nassauer Land, Amselfeld, Römische Campagna, Niederrhein, Ermland
    Hoher Sonnblick, Externsteine, Spitzbergen, Jan Mayen, Cornwall, Songaria, Songarei, Rumelia, Reunion, Cebu, Maine, Georgia, Maryland, Bắc-Bộ, Nam Bô, Jütland, Gotland
    Newfoundland, Northumberland, Cumberland, Westmorland, Sutherland, Münsterland, Szeklerland, Rheingau
    Westerwald, Odenwald, Bakonywald, Alpenvorland, Berner Oberland, Nordgriechenland, Feuerland, Hohe Tauern
    Viertel unterm Wienerwald, Nockgebiet, Ärmelkanal, Straße von Kertsch, Chiemsee, Achensee
    Innviertel, Lammertal, Rosental, Lötschental, Navistal, Inntal, Drautal, Mölltal, Murtal, Mürztal
""")
# Single names of a building or a site inside a town that no word in SPOT_WORDS betrays.
SPOTS = _names("""
    Dorotheum, Themsetunnel London, Prater, Wiener Prater, Augarten, Resselpark, Naschmarkt, Am Hof, Forum Romanum, Louvre, Hofburg, Karlskirche
    Maria am Gestade, Lateran Rom, Bastille Paris, Kapuzinergruft, Moulin de la Galette, Eifelturm, Colosseum
    Petersdom, Stephansdom, Santa Casa, Hochquellenwasserleitung I, Adelsberger Grotten, El Escorial, Alhambra
    Akropolis, Heidentor, Neue Burg, St. Stephan, Lenbachhaus, Theresienfeld (Lager), Lager (SF III), Mariendom, Kreuzgang, Karner, Krypta, Refektorium
""")
# Bare values of spatial that name no place. An event online has a venue but no place.
NO_PLACE = _names("""
    Online, online, Katholische Kirche, Church of England, Indogermanische Völker, nachtragen, Sommer, Feldpost, Italienisch Literatur, Region, u.a., gb
    cult., Cult., cult, cultivated, ex Hort., multiple locations, Multiple locations, In Hortulo proprio.
""")
# One name, two places: the Nationalbibliothek delivers "Baden" for the German state with this
# identifier and for the town near Vienna with GND 4004168-2, seen in the titles of the records.
HOMONYMS = {"https://d-nb.info/gnd/4069065-9": "region"}
# Statements that the place is unknown. pipeline/places.py knows the common ones.
UNKNOWN = re.compile(
    r"^(?:(?:entstehungs|erscheinungs|stand|verlags|druck|fund|her(?:kunfts|stellungs))?ort\s+"
    r"(?:unbekannt|unbestimmt|nicht\s+(?:ermittel\w+|bekannt))(?:\s+entstehungsort\s+unbekannt)?"
    r"|unbekannte[rs]?\s+(?:fundort|fundstelle|ort)|ohne\s+(?:orts?angabe|ortsnennung)|o\.?\s?o\.?|[\W_]*s\.?\s?l\.?"
    r"|sine\s+loc[ou]s?|s\.\s?loc\.?|not\s+applicable|null|unclear|unreadable|illegible|unleserlich|unbestimmt"
    r"|(?:place|locality)\s+unknown|[\W_]+)[\s.\])]*$",
    re.I,
)
# "sine loco" and gap marks beside a place, as in "South Africa, sine loco".
GAP = re.compile(
    r"\[?\bsine\s+loc[ou]s?\b(?:\s+(?:speciali|exacto))?\s*\]?|\[?(?:\.\.\.|…)\]?|\bs\.\s?loc\.|\bNULL\b",
    re.I,
)
# "Entstehungsort unbestimmt (Bayern?)" states an absence and still names a place.
GUESSED = re.compile(r"^Entstehungsort unbestimmt\s*\((.+)\)$")
# What a specimen label says in place of a locality, and the doubt about the one it gives.
REMARK = re.compile(r"\W*(?:photo|drawing|this is a doublet)\W*", re.I)
DOUBT = re.compile(r"\?|\b(?:most\s+)?probably\b", re.I)

BUILDING_ENDINGS = (
    r"kirche|kapelle|kloster|(?<!Ra)(?<!Pots)(?<!King)(?<!Use)dom|palais|palast|palazzo|museum|galerie|"
    r"künstlerhaus|konzerthaus|kunsthaus|rathaus|geburtshaus|gasthaus|warenhaus|landhaus|bauernhaus|wohnhaus|krankenhaus|"
    r"forsthaus|literaturhaus|filmhaus|kino|musikverein|theater|bahnhof|bauernhof|meierhof|gutshof|pfarrhof|friedhof|"
    r"brücke|spital|synagoge|universität|kaserne|bibliothek|bücherei|hofburg|kunsthalle|stadthalle|turnhalle|"
    r"denkmal|brunnen(?=\s*\()|kathedrale|basilika|münster(?=\s+\w)|abtei|gymnasium|akademie|fabrik|sternwarte|"
    r"volksschule|hochschule|hauptschule|(?:volks|burg|tier|kaiser|schloss|bota\w+|hof|palm)garten|(?<=[^\W\d_])park|autobahn|werk|untersuchungsbau|siedlung|ausstellungsgelände|kreuzgang|"
    r"ausstellungshaus|säule|kalvarienberg|sanatorium|kurhaus|werkstatt|atelier|parkplatz|haltestelle|"
    r"legionslager|gräberfeld|(?<!Kaiser)steinbruch|höhle|grotte|ruine|bergwerk|stollen|schottergrube|flughafen|gruft"
)
SPOT_WORDS = re.compile(
    rf"(?:{BUILDING_ENDINGS})\b"
    r"|^(?:Schlo(?:ss|ß)|Burg|Stift|Dom|Villa|Festung|Hotel|Café|Cafe|Hafen|Haus|Gut|Freigut|Mühle|Ruine|Kloster|Abtei|"
    r"Castello|Castel|Château|Chateau|Palazzo|Palais|Palace|Tempel|Theater|Notre-Dame|Kathedrale|Filialkirche|Atelier|"
    r"Galerie|Kunstsalon|Hof|Pfarre|Vest|Veste|Candi|Oper|Kino|Werkstätte|Ma\u2018bad)\s+\S"
    r"|\((?:\w*Kirche|Kapelle|Schloss|Burg|Stift|Kloster)\)$|^\w+er Hof$|\b(?:MuseumsQuartier|Schloss|Schloß|Burgfeld|Staatsoper|Oper|Salon|Secession|Pavillon|Canabae|Dolichenum|Lagervorstadt|Zivilstadt|"
    r"Palastruine|Castle|Church|Cathedral|Museum|Farmstead|Landesausstellungspark|Kunstsalon|Benediktinerabtei|-Haus|"
    r"-Denkmal|Antikes Stadtviertel|Krematorium|KZ|Konzentrationslager|Safaripark|Schillerhof|Karmeliterhof)\b"
    r"|\b(?:Grab|Hügel|Parz\.?|Parzelle|Flur|Raum|Fläche|Schnitt|Lager)\s*\(?[\w/]*\d|\bLager \(|\bFlur\s|\bFN\b|\bTN\b|\b[Zz]wischen\s",
    re.I,
)
STREET = re.compile(
    r"\w*(?:gasse|gässchen|stra(?:ß|ss)e|platz|zeile|allee|promenade|gürtel)(?![^\W\d_])|\wstr\.|\wg\.\s*\d|[\w-]+weg\b|\blände\b|\wlände\b"
    r"|\b(?:schotten|kärntner|opern|park|burg|stuben|kolowrat|schuberts?|universitäts|franz-josefs-|donau)(?:ring|kai)\b"
    r"|\b(?:Ring|Graben|Kohlmarkt|Kai|Street|Avenue|Straße|Via|Piazza|Platz)\s+\S|\brue d|\bnámest|\bulica\b",
    re.I,
)
# Towns whose names end or begin like a street or a building.
TOWNS = _names("""
    Tamsweg, Zeltweg, Schleswig, Eppan an der Weinstraße, Bruck an der Großglocknerstraße, Spital am Pyhrn
    Spital am Semmering, Hof am Leithaberge, Hof am Leithagebirge, Hof bei Salzburg, Rio de Janeiro, Monte Carlo
    Zell am See, See, Rio Grande, Landstraße, Wien-Landstraße, Burg bei Magdeburg, Haus im Ennstal, Haus
    Baumgarten, Weingarten, Theresienfeld, Kaisersteinbruch, Monte Cassino, Horn, Bad Münster, Mont-Saint-Michel
    Saint Palais, Spital, Spital an der Drau, Fusch an der Großglocknerstraße, Thorn, Eichhorn, Gaishorn, Ahorn
    Pockhorn, Romanshorn, Nonnenhorn, Gusswerk, Castel di Sangro, Castel Gandolfo
""")
# A house number after a word, as in "Hietzinger Hauptstraße 6" or "2294 Schlosshof 1".
NUMBERED = re.compile(
    r"[^\W\d_]{3,}\.?\s+\d{1,4}\s?[a-z]?(?:\s*[-\u2013/+.]\s*\d+\w?)*(?=$|[\s,;/)])",
    re.I,
)
POSTCODE = re.compile(r"^(?:A[- ]+|D[- ]+)?\d{4,5}\s+(?=[^\W\d_])")
ONLY_POSTCODE = re.compile(r"^\d{4,5}$")
COORDINATES = re.compile(r"\d{1,3}\s*[°º]|\b\d{1,3}[.,]\d{3,}\s*[NS]\b")
# "Praha 1" is a district, no street with a house number.
DISTRICT_NUMBER = re.compile(r"^(?:Praha|Prag|Budapest|Paris|Wien)\s\d+\.?$")
DISTRICT_OF_VIENNA = re.compile(
    r"\bWien\s*[-,]?\s*\d{1,2}\s*\.?(?=$|[,\s])|^\d{1,2}\.\s*(?:Wiener\s+)?(?:Gemeinde)?bezirk\b|^\d{1,2}(?:st|nd|rd|th) District",
    re.I,
)
VIENNA_ADDRESS = re.compile(r"^Wien\s*\d{1,2}\s*\.?\s*,\s*[^\W\d_]")
# A word for the kind of place, before the name or behind it in brackets.
AREA_WORDS = re.compile(
    r"^(?:[\w']+\s)*(?:Republic|Republik|Kingdom)\s(?:of|von)\s|\bRepublic$|\w+isches Reich$|\b(?:Ocean|Ozean)$"
)
REGION_WORDS = re.compile(
    r"^(?:Erzd|D)iözese\s|^(?:Erzb|B)istum\s|^(?:Erzh|H)erzogtum\s|^(?:Erz|Hoch)stift\s|^(?:Provinz|Provincia|Kanton|Departement|Distrikt|Regierungsbezirk|Landkreis|Kreis|"
    r"Verwaltungsbezirk|Politischer Bezirk|Bezirk|Gouvernement|Königreich|Großherzogtum|Fürstentum|Grafschaft|Markgrafschaft|"
    r"Staat|Land|Komitat|Comitatus|Insel|Halbinsel|Isola|Isole|Tal der|Piz|Monte|Mont|Mount|Lago|Lac|Cap|Kap|Serra|Sierra|Rio)\s+\S"
    r"|\((?:Bundesland|Land|Region|Kreis|Rajon|Oblast|Bezirk|historischer Bezirk|Tal|Fluss|Berg|Gebirge|Pass|Insel|Woiwodschaft|Slowenien|historische Region)\)$"
    r"|[ -](?:Gebiet|Gletscher|Alpen|Alm|Ache)$|\w(?:gebirge|gebiet|gletscher|inseln|massiv|hörner|kogel)$"
    r"|\b(?:See|Meer|Sea|Ozean|Ocean|Inseln|Islands?|Mountains|Tiefland|\w+e Schweiz|Joch|Sprachgebiet|Oblast)$|\bPatriarchat\b"
    r"|\b[Rr]egion\b|\w+(?:bahn|kanal|reichskreis)$|Reichskreis$|\w+shire$|\w+kr[aá]j$|^\w+horn$",
)
# "Neusiedl am See" and "Au am Leithagebirge" are towns, whatever the name ends with.
TOWN_ON = re.compile(
    r"\w\s*(?:\b(?:am|an der|an dem|a\.\s?d\.|a\.|an|im|in der|bei|ob der|unter)\s+\S|/\s?See\b)"
)
TOWN_WORDS = re.compile(
    r"^(?:Gemeinde|Stadt|Stadtgemeinde|Markt|Marktgemeinde|Dorf|KG|MG|OG)\s+\S|\((?:Stadt|Gemeinde\b[^)]*)\)$"
)
QUALIFIER = re.compile(r"\s*(?:\([^)]*\)?|<.*)$")
# A comma in brackets separates no step: "Semmering (Niederösterreich, Österreich)".
CHAIN = re.compile(r"\s*[,;|/\n\t](?![^()]*\))\s*|\s+oder\s+|\s*--\s*|\s+[-\u2013]\s+")
NOTES = re.compile(r"\bTVKM\b|\bInv\.\s?-?Nr|\blaut Angabe\b|\bSlg\.|https?:")

# The value says what the place has to do with the object.
ROLE_WORDING = re.compile(
    r"^Entstehungsort\b|^(?:Dargestellter Ort|Herstellungsort|Fundort|Entstehungsort|Aufnahmeort|Verlagsort|Erscheinungsort|depicted site"
    r"|place of manufacture|place of creation|find spot|(?:\w+ )?Treffpunkt|Meeting point|(?:Tour)?Start|Abfahrt(?:sort)?)\s*:"
    r"|\bgedruckt\b|\bVerlagsgewölbe\b|\[Aufnahmeort\]|\bcult(?:\.|ivat\w*|\b)|\bkultiviert\b|\bgefunden\b|\bliving specimen\b"
    r"|^Hab(?:itat)?\b\.?\s",
    re.I,
)

# Words that repeat a country, a direction or a kind of source on a specimen label
# ("Brazil, Brasilia meridionalis.", "Australia, Nov. Holl. aust. occ.").
LABEL_COUNTRY = re.compile(
    r"^(?:bra[sz]\w*|costa|ri[ck]a|nov\w*|new|holl\w*|gu[iy]an\w*|surinam\w*|ceylon\w*|ind\w*|abyssini\w*|abess\w*|philipp\w*|maurit\w*"
    r"|mexi[ck]\w*|chil[ei]\w*|peru\w*|bolivi\w*|columbi\w*|colombi\w*|venezuel\w*|cub\w*|ecuador\w*|paragua\w*|austral\w*|afgh?an\w*"
    r"|affghan\w*|n[ae]pal\w*|jap\w*|chin\w*|sin\w*|persi\w*|iran\w*|helveti\w*|suisse|schweiz|graec\w*|griechenland|gall\w*|germ\w*|hispan\w*"
    r"|ital\w*|austri\w*|hungar\w*|ungarn|turc\w*|aegypt\w*|egypt\w*|arab\w*|armeni\w*|jamai[ck]\w*|martini\w*|trinidad|trinit\w*|tobago"
    r"|senegal\w*|zeeland\w*|zealand\w*|caledon\w*|norfolk\w*|madagas\w*|brit\w*|angl\w*|afri[ck]\w*|afr|amer\w*|asi\w*|europ\w*"
    r"|or(?:ient\w*)?|occ\w*|merid\w*|austr?|bor(?:eal\w*)?|sept\w*|centr\w*|trop\w*|west\w*|east\w*|south\w*|north\w*|s|n|e|w|ins\w*|peninsul\w*"
    r"|interior|of|in|ex|and|et|the|c|fl|flora|pl\w*|hab\w*|republic\w*|islands?|reg\w*|prov\w*|superior\w*|inferior\w*|orig)$",
    re.I,
)
LABEL_LANDSCAPE = re.compile(
    r"\b(?:mt|mte|mons|mont\w*|andi\w*|andes|insula\w*|insel\w*|ins|island|isl|r|rio|river|fl(?:uv|um)\w*|sierra|serra|cordill\w*|cap|caput"
    r"|lake|lacus|plateau|peninsula|vall\w*|desert\w*|sibiri\w*|hochland|yungas|luzon|java|sumatra|borneo|natal|cret\w*|altai|caucas\w*)\b",
    re.I,
)
LABEL_LOCATOR = re.compile(
    r"\d|\b(?:prope|pr|ppe|apud|ad|inter|juxta|supra|infra|near|nächst|nahe|bei|b|zwischen|between|above|below|am|auf|along|km|nähe|station)\b",
    re.I,
)
LABEL_CAPE = re.compile(
    r"\b(?:ad )?c(?:ap|ape|aput)?\.?\s*b(?:\.|on\w*)?\s*sp\w*\.?", re.I
)
LABEL_PROVINCE = re.compile(
    r"\b(?:Prov|Pov|Dp|Dep|Dept|Distr)\.\s+[^\W\d_]+(?:\s+[A-Z][^\W\d_]+)?"
)
LABEL_GARDEN = re.compile(r"\b(?:hort|garten|garden)", re.I)
# More words than a name has: the label describes the find spot.
LABEL_NAME = 3
SAME_NAME = 0.6
CULTIVATED = re.compile(
    r"[\[\s]*(?:ex\s+hort|cult\w*)[\W\s]*(?:=?\s*cultivated)?[\]\s.?!]*", re.I
)
CONTINENTS = _names("""
    Asia, Europe, Africa, North America, South America, Central America, Oceania, Ociania, North Ameria, Australia
    Federative Republic of Brazil, Argentine Republic, Czechia, UK, Republic of Chile, Maledives, Saudia Arabia
""")
# Cities that are a province of their own.
CITY_PROVINCES = _names("""
    Wien, Vienna, Berlin, Hamburg, Bremen, Budapest, Praha, Oslo, Riga, Moskva, Beijing, Manila, Caracas, Cayenne
    Noumea, Washington, Brno-město
""")
# Second steps of specimen labels that repeat the country in Latin or German or start a description.
NO_PROVINCE = re.compile(
    r"^(?:In|Ad|Prope|Secus|Nordostufer|Livingstone|Nyassa|Scheuchzer|Presl|Drège|Regio)\b|^UBB$|^RS$|Hochland$"
    r"|^(?:Abyssinia|A?ethiopia|Armenia|Asia(?: Media| centralis)?|Balkan|Fenn\w*|Hispania|Lusitania|Rossia|Suecia|Syria|Graecia"
    r"|T[ua]r[ck]omania|\w+stania|Jugosl\w+|Slovenija|Costarica|The Republic of Georgia|Polynesia|Korea.*|Spanien|Italien|Spain)$"
)
STATES_NAMED_BY_DIRECTION = _names("""
    Western Australia, South Australia, Central, Centre, Northern, Eastern, Western, North West, South Island, North Island
    New Brunswick, New Jersey, New York, New Mexiko, New Hampshire, Southland, Westland, British Columbia, Sud
""")
FREQUENT_COUNTRY = 5
FREQUENT_PROVINCE = 5
MAX_COUNTRY = 45
ALPINE_REGIONS = re.compile(
    r"\b(?:Vorarlberg|Tirol|Südtirol|Osttirol|Salzburg|Kärnten|Steiermark|Oberösterreich|Niederösterreich|Burgenland|Deutschland|Bayern"
    r"|Schweiz|Liechtenstein|Graubünden|Engadin|Italien|Arlberg|Tannberg|Montafon|Walgau|Bregenzerwald|Ausserfern|Paznaun|Salzkammergut"
    r"|Attergau|Allgäu|Pinzgau|Pongau|Tennengau|Flachgau|Lungau|Wachau|Nibelungengau|Vintschgau|Achensee|Wörther-See|Ossiacher-See"
    r"|Rofan|Nockgebiet|Semmering|Wienerwald|Hausruckviertel|Wiener Becken|Neue Welt|Grosses Walsertal|[\w-]+-Plateau|(?!Silbertal|Spittal)\w+tal)\b"
)
MAX_NAME = 60


@dataclass(frozen=True)
class Value:
    """One place value of a record with what its entity delivers."""

    source: str
    label: str
    links: frozenset[str] = frozenset()
    ids: frozenset[str] = frozenset()
    located: bool = False
    role: str = ""


@dataclass
class Group:
    """The records of a house that hold exactly the same place values."""

    ids: list[str] = field(default_factory=list)
    samples: list[tuple[int, str, str]] = field(default_factory=list)


@dataclass
class Tally:
    """What one part says about one house, before any value is classified."""

    n: int = 0
    kept: Counter = field(default_factory=Counter)
    dated: int = 0
    persons: int = 0
    groups: dict[tuple, Group] = field(default_factory=lambda: defaultdict(Group))


def _clean_text(text: str) -> str:
    """Resolve HTML marks (eSel.at) and combined accents ("A" + diaeresis, 14 houses' umlauts)."""
    return (
        unicodedata.normalize("NFC", html.unescape(text)).replace("\xa0", " ").strip()
    )


def _label(item: object) -> tuple[str, str]:
    """One wording for one value: German, else English, else the first language given.

    A place entity of the Technisches Museum Wien carries its name in up to 25 languages.
    """
    if not isinstance(item, dict):
        return _clean_text(str(item)), ""
    if "@value" in item:
        return _clean_text(str(item["@value"])), item.get("@language") or ""
    # Universität Graz delivers "Liboje" with an empty German name beside the Slovenian one.
    names = [name for name in map(_label, items(item.get("prefLabel"))) if name[0]]
    ranked = sorted(names, key=lambda name: {"de": 0, "en": 1}.get(name[1], 2))
    if ranked:
        return ranked[0][0], ""
    # Museum Arbeitswelt delivers some places with the name as identifier: {"id": "Judikarien"}.
    name = _clean_text(str(item.get("id") or ""))
    return ("" if re.match(r"https?:|urn:", name) else name), ""


def _values(cho: dict, source: str) -> list[Value]:
    """The place values of a field. An English twin of a German literal is left out."""
    found = []
    raw = [
        item
        for item in items(cho.get(source))
        if not (isinstance(item, dict) and item.get("type") == "TimeSpan")
    ]
    german = any(
        isinstance(item, dict) and "@value" in item and item.get("@language") == "de"
        for item in raw
    )
    for item in raw:
        label, language = _label(item)
        if not label or (german and language not in ("", "de")):
            continue
        if not isinstance(item, dict) or "@value" in item:
            found.append(Value(source, label))
            continue
        own = [
            item.get("id"),
            *items(item.get("sameAs")),
            *items(item.get("exactMatch")),
        ]
        found.append(
            Value(
                source,
                label,
                frozenset(vocabularies(own)),
                frozenset(
                    known[2]
                    for uri in own
                    if isinstance(uri, str) and (known := canonical_authority(uri))
                ),
                bool(item.get("lat") and item.get("long")),
            )
        )
    return found


def _kept(value: object) -> str | None:
    """Whether currentLocation names a keeping place or only a shelfmark ("; C-39975")."""
    wordings = texts(value)
    if not wordings:
        return None
    named = any(not re.match(r"^\s*;|^[\dA-Z_]+$", wording) for wording in wordings)
    return "named" if named else "shelfmark"


def record_values(house: str, cho: dict) -> list[Value]:
    """All places of a record, from its place fields and beside its makers."""
    placed = (
        []
        if slugify(house) in COVERAGE_NOT_PLACE
        else [v for v in _values(cho, "coverage") if not coverage_is_date(v.label)]
    )
    made = [
        Value(role.field, role.place, role=role.role)
        for role in maker_roles(house, cho)
        if role.place
    ]
    return _values(cho, "spatial") + placed + made


def says_role(values: Iterable[Value]) -> bool:
    """Whether one of the known places says what it stands for."""
    return any(
        value.role or ROLE_WORDING.search(value.label)
        for value in values
        if not is_unknown(value.label)
    )


def _collect(path: Path) -> dict[str, Tally]:
    tallies: dict[str, Tally] = defaultdict(Tally)
    for record in read_part(path):
        house, cho = record["house"], record["cho"]
        tally = tallies[house]
        tally.n += 1
        coverage = _values(cho, "coverage")
        tally.persons += bool(coverage) and slugify(house) in COVERAGE_NOT_PLACE
        tally.dated += any(coverage_is_date(v.label) for v in coverage)
        kept = _kept(cho.get("currentLocation"))
        tally.kept[kept] += 1
        values = record_values(house, cho)
        if not values and not kept:
            continue
        key = (
            tuple(
                sorted(
                    set(values),
                    key=lambda v: (v.source, v.label, v.role, sorted(v.ids)),
                )
            ),
            kept,
        )
        group = tally.groups[key]
        group.ids.append(record["id"])
        title = next(iter(texts(cho.get("title"))), "")
        group.samples = sorted(
            [*group.samples, (abs(len(title) - 40), record["id"], title)]
        )[:2]
    return {
        house: Tally(t.n, t.kept, t.dated, t.persons, dict(t.groups))
        for house, t in tallies.items()
    }


def _merge(parts: list[dict[str, Tally]]) -> dict[str, Tally]:
    houses: dict[str, Tally] = defaultdict(Tally)
    for part in parts:
        for name, tally in part.items():
            house = houses[name]
            house.n += tally.n
            house.kept += tally.kept
            house.dated += tally.dated
            house.persons += tally.persons
            for key, group in tally.groups.items():
                house.groups[key].ids += group.ids
                house.groups[key].samples = sorted(
                    house.groups[key].samples + group.samples
                )[:2]
    return houses


@cache
def bare_name(label: str) -> str:
    """The name a value is compared by: without role prefix, brackets, question mark and gap marks."""
    text = GUESSED.sub(r"\1", GAP.sub(" ", label))
    text = places.clean_label(text, "spatial").cleaned
    return re.sub(r"\s+", " ", text).strip(" ,;:.|[]")


def is_unknown(label: str) -> bool:
    cleaned = places.clean_label(label, "spatial")
    return bool(
        cleaned.placeholder
        or UNKNOWN.match(label)
        or UNKNOWN.match(cleaned.cleaned)
        or UNKNOWN.match(bare_name(label).strip("()"))
        or not bare_name(label)
    )


def _finest(forms: list[str]) -> str:
    return min(forms, key=RANK.__getitem__)


def _name_form(name: str) -> str | None:
    """The form of one name without its context, None when nothing but the name is given."""
    if name in AREAS or (name.capitalize() in AREAS and name.isupper()):
        return "area"
    if name in REGIONS or (name.capitalize() in REGIONS and name.isupper()):
        return "region"
    if name in SPOTS:
        return "spot"
    plain = QUALIFIER.sub("", name).strip()
    district = plain.removeprefix("Wien-").strip()
    if TOWN_WORDS.search(name) or plain in TOWNS or district in places.DISTRICT_BY_NAME:
        return "town"
    if SPOT_WORDS.search(plain) or STREET.search(plain):
        return "spot"
    if TOWN_ON.search(plain):
        return "town"
    if AREA_WORDS.search(name):
        return "area"
    if REGION_WORDS.search(name):
        return "region"
    if plain != name and plain in AREAS | REGIONS:
        return "area" if plain in AREAS else "region"
    return None


def place_form(label: str) -> str:
    """The form of a value as most houses write it: one name or a chain of names."""
    text = bare_name(label)
    if text in NO_PLACE or NOTES.search(text):
        return "other"
    if COORDINATES.search(text):
        return "spot"
    if (
        DISTRICT_NUMBER.match(text)
        or places.vienna_district(text)
        or (DISTRICT_OF_VIENNA.search(text) and not VIENNA_ADDRESS.search(text))
    ):
        return "town"
    rest = POSTCODE.sub("", text)
    if NUMBERED.search(
        re.sub(
            r"\bWien\s*\d{1,2}\b|\b\d{4}\s+(?=Wien\b)|\bund\s+(?=\d{4}\b)",
            "Wien ",
            rest,
        )
    ):
        return "spot"
    parts = CHAIN.split(text)
    if len(parts) == 1:
        return _name_form(rest) or ("other" if len(text) > MAX_NAME else "town")
    if _behind_postcode(parts):
        return "spot"
    named = [
        POSTCODE.sub("", part).strip(" .")
        for part in parts
        if part and not ONLY_POSTCODE.match(part)
    ]
    forms = [_name_form(name) or "town" for name in named]
    if "Salzburg" in named and "region" in forms and forms.count("town") == 1:
        # "Pinzgau, Salzburg" names the state, "Salzburg, Österreich" the town.
        return "region"
    form = _finest(forms) if forms else "town"
    if (
        form == "town"
        and re.match(r"Wien 1\.,", text)
        and named[-1] not in places.DISTRICT_BY_NAME
    ):
        # Inside the first district only buildings, squares and monuments follow ("Wien 1., Wiener Urania").
        return "spot"
    return form


def _behind_postcode(parts: list[str]) -> bool:
    """A postcode fixes the town, so a further name behind it is a site ("1220 Wien, Donaupark")."""
    at = next(
        (
            i
            for i, part in enumerate(parts)
            if ONLY_POSTCODE.match(part) or POSTCODE.match(part)
        ),
        None,
    )
    if at is None:
        return False
    return any(
        part and _name_form(part) in (None, "spot") and part not in places.TEXT_STATES
        for part in parts[at + 1 :]
    )


def _plain(word: str) -> str:
    """A word without accents, so that "Ceara" on a label equals the province "Ceará"."""
    return "".join(
        c
        for c in unicodedata.normalize("NFD", word.lower())
        if not unicodedata.combining(c)
    )


def _repeats(word: str, known: list[str]) -> bool:
    """Whether a label word is another spelling of a province word ("Goyaz" for "Goiás")."""
    plain = _plain(word)
    return any(
        plain[0] == other[0]
        and SequenceMatcher(None, plain, other).ratio() >= SAME_NAME
        for other in known
    )


def _label_form(text: str, province: str = "") -> str | None:
    """The form of what a specimen label adds to country and province, None when it adds nothing."""
    text = (
        re.sub(r"\[[^\]]*\]?", " ", text)
        if re.sub(r"\[[^\]]*\]?|\W", "", text)
        else text
    )
    found = []
    for pattern in (LABEL_CAPE, LABEL_PROVINCE):
        text, n = pattern.subn(" ", text)
        found += ["region"] * bool(n)
    known = [_plain(word) for word in re.findall(r"[^\W\d_]{3,}", province)]
    words = [
        word
        for word in re.findall(r"[^\W_]+", text)
        if not LABEL_COUNTRY.match(word) and not _repeats(word, known)
    ]
    if not words:
        return found[0] if found else None
    name = text.strip(" .;:")
    if re.fullmatch(r"[^\W\d_]+ (?:am|an der|im|in der|bei) [^\W\d_]+", name):
        return "town"
    if (
        SPOT_WORDS.search(text)
        or LABEL_LOCATOR.search(text)
        or len(words) > LABEL_NAME
        or LABEL_GARDEN.search(text)
    ):
        return "spot"
    if (named := _name_form(name)) and named != "town":
        return named
    return "region" if LABEL_LANDSCAPE.search(text) else "town"


def _natural_history(label: str, countries: set[str], provinces: set[str]) -> str:
    """The form of a find spot on a specimen of the Naturhistorisches Museum Wien.

    Three patterns stand side by side: "Country, Province, wording of the label",
    "locality | province | country | continent", and the wording of the label alone.
    """
    text = re.sub(r"\s+", " ", DOUBT.sub(" ", GAP.sub(" ", label)))
    text = text.strip(" ,;|").lstrip(". ,")
    if text in NO_PLACE or CULTIVATED.fullmatch(text) or REMARK.fullmatch(text):
        return "other"
    if COORDINATES.search(text):
        return "spot"
    if text.startswith("AUT / ") or text.endswith("/ Österreich"):
        return place_form(text)
    if "|" in text:
        forms = [
            _pipe_form(part.strip(" ."), countries, provinces)
            for part in text.split("|")
            if part.strip()
        ]
        return _finest(forms)
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if not parts:
        return "other"
    forms, province = [], ""
    if parts[0] in countries or parts[0].strip(" .") in AREAS:
        forms.append("area")
        parts = parts[1:]
        if parts and parts[0] == "Islamic Republic of":
            parts = parts[1:]
        if parts and parts[0].strip(" .") in provinces:
            province = parts[0].strip(" .")
            forms.append("town" if province in CITY_PROVINCES else "region")
            parts = parts[1:]
    if found := parts and _label_form(", ".join(parts), province):
        forms.append(found)
    return _finest(forms) if forms else "area"


def _pipe_form(part: str, countries: set[str], provinces: set[str]) -> str:
    """The form of one step in "Kumi, Island Euboea | Greece"."""
    if (
        part in CONTINENTS
        or part in countries
        or part in AREAS
        or part.capitalize() in AREAS
    ):
        return "area"
    if part in CITY_PROVINCES:
        return "town"
    if part in provinces or part in REGIONS:
        return "region"
    steps = [step for step in re.split(r",\s*", part) if step]
    return _finest([_label_form(step) or "area" for step in steps]) if steps else "area"


def _alpine_views(label: str) -> str:
    """Chains without a separator, as in "Vorarlberg Rheintal Bregenz"."""
    if label.strip() in AREAS | REGIONS:
        return place_form(label)
    return "town" if ALPINE_REGIONS.sub("", label).strip(" -") else "region"


def _vocabulary(houses: dict[str, Tally]) -> tuple[set[str], set[str], set[str]]:
    """What the export itself knows: towns by postcode or by two houses, countries and provinces of specimens."""
    users: dict[str, set[str]] = defaultdict(set)
    towns, countries, provinces = set(), Counter(), Counter()
    for name, house in houses.items():
        for values, _ in house.groups:
            for value in values:
                if name == NATURAL_HISTORY:
                    parts = [part.strip() for part in value.label.split(",")]
                    if len(parts) > 2 and "|" not in value.label:
                        countries[parts[0]] += 1
                        provinces[parts[1]] += 1
                    continue
                for part in re.split(r"\s*[,\n]\s*", value.label):
                    if POSTCODE.match(part):
                        towns.add(POSTCODE.sub("", part).strip())
                if name != VENUES and name not in CHARTERS:
                    users[bare_name(value.label)].add(name)
    towns |= {name for name, by in users.items() if len(by) > 1}
    named = {
        name
        for name, n in countries.items()
        if n >= FREQUENT_COUNTRY and re.fullmatch(r"[^\W\d_][^\d.\[\]:\"]+", name)
    }
    named = {name for name in named if len(name) < MAX_COUNTRY} - {"Wien", "Scheuchzer"}
    states = {
        name
        for name, n in provinces.items()
        if n >= FREQUENT_PROVINCE
        and re.fullmatch(r"[^\W\d_][^\d.\[\]:\"]+", name)
        and _is_province(name, named)
    }
    return towns - {""}, named, states


def _is_province(name: str, countries: set[str]) -> bool:
    """Whether the second step of a specimen label names a province and not the country again."""
    if name in STATES_NAMED_BY_DIRECTION:
        return True
    repeated = all(LABEL_COUNTRY.match(word) for word in re.findall(r"[^\W_]+", name))
    return not (
        repeated
        or name in countries
        or name in AREAS
        or name == "Islamic Republic of"
        or NO_PROVINCE.search(name)
    )


def _reader(
    house: str, towns: set[str], countries: set[str], provinces: set[str]
) -> Callable[[str], str]:
    """The reading of a value in this house."""
    if house == NATURAL_HISTORY:
        return partial(_natural_history, countries=countries, provinces=provinces)
    if house == ALPINE_VIEWS:
        return _alpine_views

    def venue(label: str) -> str:
        """eSel.at names venues of events, so an unknown name is a venue and no town."""
        form, name = place_form(label), bare_name(label)
        known = name in towns or POSTCODE.match(name) or DISTRICT_OF_VIENNA.search(name)
        return (
            form
            if form in ("region", "area", "spot")
            or name in NO_PLACE
            or NOTES.search(name)
            or known
            else "spot"
        )

    def charter(label: str) -> str:
        """Names copied from medieval sources ("Weizznberch"): only a name another house knows is placed."""
        form = place_form(label)
        return "other" if form == "town" and bare_name(label) not in towns else form

    if house in CHARTERS:
        return charter
    return venue if house == VENUES else place_form


def _house_town(house: str, towns: set[str]) -> set[str]:
    """The towns a house states in its own name ("Museum Horn", "Wienbibliothek im Rathaus")."""
    if "Wien" in house or "wien" in house:
        return {"Wien"}
    if "St. Pölten" in house:
        return {"St. Pölten", "Sankt Pölten"}
    words = re.findall(r"[^\W\d_]+", house)
    names = {
        form for word in words for form in (word.capitalize(), word.removesuffix("er"))
    }
    return {
        name for name in names if name in towns and _name_form(name) in (None, "town")
    } - HOUSE_WORDS


def _in_house_town(place: str, own: set[str]) -> bool:
    """Whether a place lies in the town of the house, as "1. Bezirk: Innere Stadt, Wien" does."""
    return any(re.search(rf"(?<!\w){re.escape(town)}(?!\w)", place) for town in own)


# Words in names of houses that are also names of places.
HOUSE_WORDS = _names(
    "Haus, Museum, Stift, Alte, Archiv, Franz, Institut, Hof, Burg, Berg, Kunst, Stadt, Natur, Land, Otto, Bad, Sankt"
)


def _summary(
    name: str, house: Tally, towns: set[str], read: Callable[[str], str]
) -> tuple[dict, list[str], set[str], set[str]]:
    """The result of one house, its filled ids, and its place names and place identifiers."""
    states, forms, meanings, fields, linked, top, form_top = (
        Counter() for _ in range(7)
    )
    detail: Counter = Counter()
    names: set[str] = set()
    ids: set[str] = set()
    filled: list[str] = []
    candidates: dict[str, list] = defaultdict(list)
    for (values, kept), group in house.groups.items():
        size = len(group.ids)
        usable = [value for value in values if not is_unknown(value.label)]
        if not usable:
            states["unknown" if values else "aside"] += size
            if not values:
                detail[f"aside_{kept}"] += size
            continue
        states["filled"] += size
        filled += group.ids
        read_forms = {
            value: HOMONYMS.get(min(value.ids, default="")) or read(value.label)
            for value in usable
        }
        form = _finest(list(read_forms.values()))
        forms[form] += size
        meanings["wording" if says_role(usable) else "open"] += size
        fields.update(dict.fromkeys({value.source for value in usable}, size))
        vocabulary = set().union(*(value.links for value in usable))
        linked.update(
            dict.fromkeys(vocabulary | ({"any"} if vocabulary else set()), size)
        )
        labels = {value.label for value in usable}
        top.update(dict.fromkeys(labels, size))
        form_top.update(dict.fromkeys({bare_name(label) for label in labels}, size))
        names |= {bare_name(label) for label in labels}
        ids |= set().union(*(value.ids for value in usable))
        detail["at_maker_only"] += size * all(value.role for value in usable)
        # The maker of a work that the object only depicts, as on a photograph of a chair.
        detail["role_of_depicted_only"] += size * all(
            re.search(r"\b(?:abgebildet|dargestellt)en\b", value.role)
            for value in usable
        )
        detail["with_coordinates"] += size * any(value.located for value in usable)
        detail["coordinates_in_wording"] += size * any(
            COORDINATES.search(value.label) for value in usable
        )
        detail["several_places"] += size * (
            len({bare_name(label) for label in labels}) > 1
        )
        shown = min(
            (v for v in usable if read_forms[v] == form),
            key=lambda v: (len(v.label), v.label),
        )
        candidates[form] += [(-size, sample, shown) for sample in group.samples]
    states["empty"] = house.n - sum(states.values())
    first = (
        min(form_top, key=lambda label: (-form_top[label], label)) if form_top else None
    )
    own = _house_town(name, towns)
    result = {
        "n": house.n,
        **{state: states[state] for state in ("filled", "unknown", "aside", "empty")},
        "forms": {
            form["key"]: forms[form["key"]] for form in FORMS if forms[form["key"]]
        },
        "meanings": {key: meanings[key] for key in ("field", "wording", "open")}
        if filled
        else {},
        "fields": dict(sorted(fields.items())),
        "linked": {
            "any": linked["any"],
            **{key: linked[key] for key in sorted(linked) if key != "any"},
        },
        "top": [
            [label, n]
            for label, n in sorted(top.items(), key=lambda item: (-item[1], item[0]))[
                :10
            ]
        ],
        "examples": _examples(candidates),
        "detail": {
            "distinct_places": len(names),
            "at_maker_only": detail["at_maker_only"],
            "role_of_depicted_only": detail["role_of_depicted_only"],
            "with_coordinates": detail["with_coordinates"],
            "coordinates_in_wording": detail["coordinates_in_wording"],
            "several_places": detail["several_places"],
            "most_frequent_place": first,
            "most_frequent_records": form_top[first] if first else 0,
            "town_in_house_name": sorted(own),
            "most_frequent_is_house_town": _in_house_town(first, own)
            if first and own
            else None,
            "keeping_place_named": house.kept["named"],
            "shelfmark_only": house.kept["shelfmark"],
            "aside_named": detail["aside_named"],
            "aside_shelfmark": detail["aside_shelfmark"],
            "coverage_is_date": house.dated,
            "coverage_is_person": house.persons,
        },
    }
    return result, filled, names, ids


def _examples(candidates: dict[str, list]) -> list[dict]:
    """Two records per form from its most frequent values, each with another value."""
    found = []
    for form in RANK:
        shown: list[str] = []
        for _, (_, record, title), value in sorted(
            candidates[form], key=lambda c: (c[0], c[1])
        ):
            if value.label not in shown and len(shown) < 2:
                shown.append(value.label)
                found.append(
                    {
                        "form": form,
                        "field": value.source,
                        "value": f"{value.role}: {value.label}"
                        if value.role
                        else value.label,
                        "title": title,
                        "id": record,
                    }
                )
    return found


def build() -> dict:
    houses = _merge(map_parts(_collect))
    towns, countries, provinces = _vocabulary(houses)
    result = {"question": "where", "forms": FORMS, "meanings": MEANINGS, "houses": {}}
    filled: list[str] = []
    users: dict[str, dict[str, set[str]]] = {
        "names": defaultdict(set),
        "ids": defaultdict(set),
    }
    for name in sorted(houses):
        read = lru_cache(maxsize=None)(_reader(name, towns, countries, provinces))
        result["houses"][name], house_filled, names, ids = _summary(
            name, houses[name], towns, read
        )
        filled += house_filled
        for place in names:
            users["names"][place].add(name)
        for identifier in ids:
            users["ids"][identifier].add(name)
    result["shared"] = {
        kind: {
            "distinct": len(by),
            "in_two_houses_or_more": sum(len(h) > 1 for h in by.values()),
        }
        for kind, by in users.items()
    }
    write(result, filled)
    return result


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    result = build()
    houses = result["houses"].values()
    total = sum(house["n"] for house in houses)
    for state in ("filled", "unknown", "aside", "empty"):
        print(
            f"{state:8} {sum(h[state] for h in houses):>9,} {sum(h[state] for h in houses) / total:6.1%}"
        )
    for form in FORMS:
        n = [h["forms"].get(form["key"], 0) for h in houses]
        print(f"{form['key']:8} {sum(n):>9,} in {sum(map(bool, n))} houses")
    large = [h["filled"] / h["n"] for h in houses if h["n"] >= 100]
    print(
        f"mean share over {len(large)} houses with 100 records or more: {sum(large) / len(large):.1%}"
    )
    print(f"shared: {result['shared']}")


if __name__ == "__main__":
    main()
