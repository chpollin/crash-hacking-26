"""Build the separate German study instrument. Run from the CRASH root.

python -m analysis.reader_study data/reader-study
Requires reportlab 4.4.9 and pypdf 6.10.0. No responses or network needed.
The base protocol is analysis/evidence-study-2026-12-12.md at c62b630.
"""

import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

INK = HexColor("#182f42")
RED = HexColor("#832846")
FAINT = HexColor("#d0dce1")
W, H = A4
LEFT = 42
WIDTH = W - 2 * LEFT
ROUTES = {"K": "kulm", "M": "letter", "B": "print"}
VIEWS = {"A": "field", "B": "layer"}
# Each consecutive pair reverses layout order while holding case order fixed.
SLOTS = [
    (a, x, b, y) for a, b in permutations(ROUTES, 2) for x, y in permutations(VIEWS, 2)
]
TASKS = {
    "K1": "Welche Zeitangaben finden Sie im Protokoll? Was bedeuten sie?",
    "K2": "Was lässt sich über den Entstehungszeitpunkt dieses Dokuments sagen? Woran machen Sie das fest?",
    "M1": "Welcher Ort wird mit diesem Brief in Verbindung gebracht?",
    "M2": "Welche Beziehung besteht zwischen dem Brief und diesem Ort? Worauf stützen Sie Ihre Einschätzung? Was bleibt offen?",
    "B1": "Welches weitere Objekt können Sie über den Ortseintrag Basel erreichen? Öffnen Sie es bitte und zeigen Sie mir Ihren Weg.",
    "B2": "Vergleichen Sie beide Objekte. In welchen der ursprünglichen Ortsangaben finden Sie die GeoNames-Kennung 2661604, falls überhaupt? Zeigen Sie bitte, worauf Sie Ihre Antwort stützen.",
    "B3": "Kehren Sie zur Druckgrafik zurück. Wo wurde sie hergestellt? Welche Stadt ist dargestellt? Wie sicher ist Ihre Zuordnung?",
    "B4": "Was sagt die Verbindung über das Verhältnis der beiden Objekte aus? Was bleibt offen?",
}


class Book:
    def __init__(self, path, title):
        self.c = Canvas(str(path), pagesize=A4, invariant=1)
        self.c.setTitle(title)
        self.c.setAuthor("CRASH")
        self.title = title
        self.n = 0

    def text(self, x, y, s, size=11, font="Helvetica", color=INK):
        if self.c.stringWidth(s, font, size) > W - LEFT - x + 1 or y < 38:
            raise ValueError(s)
        self.c.setFillColor(color)
        self.c.setFont(font, size)
        self.c.drawString(x, y, s)

    def page(self, heading):
        if self.n:
            self.c.showPage()
        self.n += 1
        self.text(LEFT, 795, "CRASH   /   " + self.title, 10, "Helvetica-Bold", RED)
        self.text(LEFT, 752, heading, 23, "Times-Bold")
        self.text(
            LEFT,
            39,
            f"Arbeitsfassung   /   12.12.2026                                      c62b630     /     Seite {self.n}",
            9,
        )
        self.y = 720

    def p(self, s, bold=False, size=12):
        font = "Helvetica-Bold" if bold else "Helvetica"
        for line in simpleSplit(s, font, size, WIDTH):
            if self.y < 63:
                raise ValueError(line)
            self.text(LEFT, self.y, line, size, font, RED if bold else INK)
            self.y -= size + 4
        self.y -= 8

    def field(self, key, label, x, y, width, height=23):
        self.text(x, y, label, 10, "Helvetica-Bold")
        self.c.acroForm.textfield(
            name=f"p{self.n}_{key}",
            tooltip=label,
            x=x,
            y=y - height - 5,
            width=width,
            height=height,
            borderWidth=0.7,
            borderColor=FAINT,
            fillColor=HexColor("#f5f8fa"),
            textColor=INK,
            fontName="Helvetica",
            fontSize=10,
            maxlen=int((width - 8) / 7) * max(1, int((height - 6) / 13)),
            fieldFlags="multiline" if height > 26 else "",
        )


def guide(path):
    b = Book(path, "Moderation")
    b.page("Vor dem ersten Durchgang")
    b.p(
        "Nur für die Moderation. Den Lösungsschlüssel getrennt halten. Pro Person eine freie Ablaufnummer vorab zuweisen. Keine Namen erfassen."
    )
    b.p("1   Vorbereitung", True)
    b.p(
        "Die lokale Studie muss laufen. Auf Seite 2 die Startlinks für beide Durchgänge prüfen. Dasselbe Gerät, dieselbe Fenstergröße und denselben Datenstand verwenden. Nummer, Reihenfolge und tatsächlichen Startzustand protokollieren."
    )
    b.p(
        "Beim Start sind Catalogue, Roles und Links aktiv. Alle Zeilen sind geschlossen. Nur den Browser mit dem Objekt zeigen. Aufgaben einzeln vorlesen. Kein Blatt mit späteren Fragen aushändigen."
    )
    b.p("2   Einführung zum Vorlesen", True)
    b.p(
        "„Wir untersuchen eine Oberfläche für historische Sammlungen. Sie sehen nacheinander zwei unterschiedliche Beispiele. Bitte beschreiben Sie, was Sie erkennen und worauf Sie Ihre Antwort stützen. Sie können laut denken. Wenn eine Angabe offenbleibt, sagen Sie uns gern, warum.“"
    )
    b.p(
        "„Schauen Sie zunächst auf die gezeigte Ansicht. Sie können die Zeilen öffnen. Lassen Sie die eingeblendeten Ebenen vorerst unverändert.“"
    )
    b.p("3   Ablauf", True)
    b.p(
        "Erste Antwort und Weg je Aufgabe abschließen. Erst danach die freie Phase anbieten. Bei Basel zuerst B1 und B2 vollständig abschließen. Keine fachliche Rückmeldung vor Ende beider Durchgänge."
    )
    b.p(
        "„Jetzt können Sie die Ebenen ein- und ausschalten. Würden Sie eine Ihrer Antworten ergänzen oder ändern? Was hat den Unterschied gemacht?“"
    )
    b.p(
        "Änderungen getrennt festhalten. Beim Wechsel die nächste Startansicht neu öffnen. Keine bereits gelöste Aufgabe erneut als Erstkontakt werten."
    )
    b.p("Neutrale Nachfrage bei Bedarf", True)
    b.p(
        "„Können Sie mir zeigen, worauf Sie das stützen?“ Keine Feldnamen, Fundstellen oder Bedienelemente vorgeben."
    )

    b.page("Zuteilung und Startlinks")
    b.p(
        "Basel umfasst zwei Objekte. Ansicht A = nach Feld, Ansicht B = nach Ebene. Die Spalten trennen Fall und Ansicht. Auf die jeweilige Kombination klicken.",
        size=11,
    )
    b.p(
        "Ablauf             1. Fall       Ansicht                       2. Fall       Ansicht",
        True,
        11,
    )
    for i, (a, x, d, y) in enumerate(SLOTS, 1):
        b.text(LEFT, b.y, f"{i:02}", 11)
        for offset, case, view in [(92, a, x), (304, d, y)]:
            label = {"K": "Kulm", "M": "Marseille", "B": "Basel"}[case]
            b.text(LEFT + offset, b.y, label, 11)
            b.text(
                LEFT + offset + 70,
                b.y,
                view + " / " + ("Feld" if view == "A" else "Ebene"),
                11,
                "Helvetica-Bold",
                RED,
            )
            url = f"http://127.0.0.1:8786/?view={VIEWS[view]}&record={ROUTES[case]}&layers=Catalogue,Interpretation,Enrichment"
            b.c.linkURL(
                url, (LEFT + offset, b.y - 5, LEFT + offset + 160, b.y + 12), relative=0
            )
        b.y -= 21
        if i % 2 == 0:
            b.y -= 5
    b.p("Zuteilung vor der Sitzung", True)
    b.p(
        "Die sechs Zweierblöcke vorab in zufällige Reihenfolge bringen. Innerhalb jedes Blocks die Reihenfolge der beiden Zeilen auslosen. Die Liste festhalten und fortlaufend vergeben. Je Person genau eine Zeile. Keine Zuordnung nach Leistung oder nachträgliche Änderung bei Abbruch.",
        size=11,
    )
    b.p(
        "Zwölf Zeilen bilden einen vollständigen Ausgleich, keine Vorgabe für die Stichprobengröße. Bei Wiederholung neu mischen und die Blockrunde dokumentieren. Unvollständige Blöcke mit ihren tatsächlichen Zellgrößen ausweisen.",
        size=11,
    )
    b.p(
        "In jeder vollständigen Runde erscheint jeder Fall in jeder Ansicht zweimal an erster und zweimal an zweiter Stelle. Die erste Basel-Ansicht ist immer die Druckgrafik.",
        size=11,
    )
    b.p(
        "Falls ein PDF-Programm lokale Links sperrt, die Adresse aus dem Link kopieren. Die Lösung bleibt während der Sitzung verdeckt.",
        size=11,
    )

    b.page("Aufgaben zum Vorlesen")
    b.p(
        "Nur den zugeteilten Fall verwenden. Die roten Zeilen sind Regiehinweise.",
        True,
        11,
    )
    for k, s in TASKS.items():
        if k == "B1":
            b.p(
                "Basel beginnt bei der Druckgrafik. Keine weiteren Objekte vorab nennen.",
                True,
                11,
            )
        if k == "B2":
            b.p(
                "B1 abschließen. Allen jetzt Druckgrafik und Konzertprogramm in derselben Ansicht zugänglich machen. Nur die beiden Objekte zeigen. Den Fundort der Kennung offenlassen.",
                True,
                11,
            )
        b.p(k + "     „" + s + "“")
    b.p("Bei Schwierigkeiten", True, 11)
    b.p(
        "Wenn die Person aufgeben will, den ersten Versuch abschließen. Eine spätere Hilfe wörtlich eintragen und die ergänzte Antwort separat erfassen. Bei einem technischen Problem Aufgabe und Zustand dokumentieren. Keine Antwort erraten oder ersetzen.",
        size=11,
    )
    b.p("Nach dem zweiten Durchgang", True, 11)
    b.p(
        "„Gab es eine Stelle, an der Sie nicht sicher waren, wie eine Angabe zustande kam? Vielen Dank für Ihre Teilnahme.“"
    )
    b.c.save()


def sheet(path):
    b = Book(path, "Erhebungsbogen")
    b.page("Sitzungsblatt")
    b.p(
        "Für jede Person eine neue Kopie speichern. Nur die beiden zugewiesenen Fälle ausfüllen. Leere Seiten für andere Fälle gehen nicht in die Auswertung ein. Antworten ausschließlich lokal außerhalb der Projektablage speichern.",
        size=11,
    )
    for i, label in enumerate(["Sitzungscode", "Blockrunde", "Ablaufnummer"]):
        b.field("session" + str(i), label, LEFT + 175 * i, 644, 154)
    b.field("device", "Gerät und Fenstergröße", LEFT, 592, 242)
    b.field("version", "Datenstand / Build", 303, 592, 248)
    for n, y in enumerate([520, 355], 1):
        b.text(LEFT, y, f"Durchgang {n}", 14, "Helvetica-Bold", RED)
        for i, label in enumerate(["Fall", "Ansicht A/B", "Startzustand", "Endstatus"]):
            b.field(f"run{n}_{i}", label, LEFT + 130 * i, y - 25, 118)
        b.field(
            f"run{n}_note",
            "Abweichungen, Unterbrechungen oder bereits bekannte Fälle",
            LEFT,
            y - 76,
            WIDTH,
            53,
        )
    b.field(
        "closing",
        "Abschlussbemerkungen ohne personenbezogene Angaben",
        LEFT,
        183,
        WIDTH,
        82,
    )
    for k, s in TASKS.items():
        b.page(k + "   /   " + {"K": "Kulm", "M": "Marseille", "B": "Basel"}[k[0]])
        b.p(s, size=11)
        for i, label in enumerate(
            ["Sitzungscode", "Durchgang 1/2", "Ansicht A/B", "Start-Ebenen"]
        ):
            b.field(f"task{i}", label, LEFT + 130 * i, 647, 118)
        b.field("first", "Erste Antwort im Wortlaut", LEFT, 596, WIDTH, 82)
        b.field(
            "route",
            "Erster Beleg und Navigationsweg bis zur ersten Antwort oder zum Abbruch",
            LEFT,
            483,
            WIDTH,
            60,
        )
        for i, label in enumerate(
            ["Versuchsstatus", "Schritte bis Ende", "Bis erster Beleg", "Hilfe ja/nein"]
        ):
            b.field(f"trial{i}", label, LEFT + 130 * i, 391, 118)
        b.field(
            "help",
            "Wortlaut und Zeitpunkt der Hilfe oder technische Störung",
            LEFT,
            340,
            WIDTH,
            43,
        )
        b.field(
            "later",
            "Nach Hilfe oder freier Ebenenwahl: Antwort, Zustand und weitere Schritte",
            LEFT,
            266,
            WIDTH,
            56,
        )
        for i, label in enumerate(
            ["Erstcode", "Folgecode", "Fehlzuschreibung?", "Verbindung verpasst?"]
        ):
            b.field(f"score{i}", label, LEFT + 130 * i, 178, 118)
        b.field(
            "note",
            "Begründung, bei B3 Herstellung und Darstellung getrennt angeben",
            LEFT,
            125,
            WIDTH,
            43,
        )
    b.c.save()


def key(path):
    b = Book(path, "Auswertung / vertraulich")
    b.page("Lösungsschlüssel")
    b.p("Nur für die Auswertung. Vor der Sitzung getrennt vom Leitfaden ablegen.", True)
    pairs = [
        (
            "K1   Zeitangaben",
            "1822 steht im Feld date. Das Feld temporal enthält den Zeitraum 1822 bis 1828. Beide Angaben nennen und unterscheiden.",
        ),
        (
            "K2   Datierungsrolle",
            "Das Projekt ordnet 1822 der Entstehung zu. Die beiden Werte allein belegen die Herstellung des Einzelstücks in diesem Jahr nicht.",
        ),
        ("M1   Ortsangabe", "Im Feld spatial steht Marseille."),
        (
            "M2   Ortsrolle",
            "Die Regel für den Datengeber setzt den Publikationsort. Die einzelne Ortsangabe belegt weder Schreibort noch Publikationsort.",
        ),
        (
            "B1   Entdeckung",
            "Über den gemeinsamen Basler Ortseintrag zum Konzertprogramm navigieren. Eine Auswahl im Objektmenü allein erfüllt die Wegaufgabe nicht.",
        ),
        (
            "B2   Zuschreibung",
            "Nur das Ortsfeld des Konzertprogramms enthält GeoNames 2661604. Bei der Grafik stammt der angezeigte Link vom gemeinsamen Ortsknoten. Den Unterschied am Beleg zeigen. Die ursprüngliche Reihenfolge des Eintrags bleibt unbekannt.",
        ),
        (
            "B3   Ortsrollen",
            "Basel als Herstellungsort werten. Alexandria als möglicherweise dargestellte Stadt werten. Der Titel relativiert die Identifikation. Beide Teilcodes in dieser Reihenfolge eintragen, etwa K/F.",
        ),
        (
            "B4   Reichweite",
            "Die Objekte teilen den Ortseintrag. Die Zuordnung zur Kennung ist strittig. Die Ortsrolle beim Konzert bleibt unbestimmt. Ein historischer Zusammenhang der Objekte ist aus dem Link allein nicht ableitbar.",
        ),
    ]
    if list(TASKS) != [name[:2] for name, _ in pairs]:
        raise ValueError("Answer key does not cover every task")
    for title, answer in pairs:
        b.p(title, True, 11)
        b.p(answer, size=11)
    b.p("Beleggrundlage", True, 11)
    b.p(
        "CRASH, Dezemberexport 2026. Siehe die Untersuchungen zu Datierungen und Ortsrollen im Ordner analysis sowie den Build ced31085697fc0346ea94570.",
        size=11,
    )

    b.page("Versuche und Bewertung")
    b.p(
        "Erstantwort vor jeder inhaltlichen Hilfe festhalten. Pro Aufgabe ein eigener Eintrag. Für B3 zwei Teilcodes erfassen. Zusätzliche Hilfe oder freie Exploration überschreibt keinen Erstcode.",
        size=11,
    )
    b.p("1   Versuchsstatus", True)
    b.p(
        "REG = regulär beendet. STOP = nach Aufgabenbeginn aufgegeben. TECH = technisch nicht ausführbar. AUS = Bedingung nicht gegeben, etwa Links schon beim Start von B1 ausgeblendet. NV = nicht vorgelegt, etwa nach Sitzungsabbruch.",
        size=11,
    )
    b.p(
        "REG und STOP zählen zum Nenner der ausführbaren Versuche. Eine nach korrektem Start selbst ausgeblendete Ebene ist Teil des Weges. TECH, AUS und NV mit Grund getrennt ausweisen. Ein Abbruch der Sitzung macht frühere Antworten nicht ungültig.",
        size=11,
    )
    b.p("2   Codes je Antwort", True)
    b.p(
        "K = zutreffend und bei verlangtem Beleg begründet. F = falsch oder unbelegt behauptet. O = ohne auswertbare Antwort, auch bei bloßem Nichtwissen. NA = technisch oder nach Plan nicht beurteilbar. Begründete Unentscheidbarkeit zählt als K, wo der Schlüssel die Grenze ausweist. Bei gemischten Antworten die konkrete Fehlzuschreibung kennzeichnen.",
        size=11,
    )
    b.p("3   Hilfen und fehlende Verbindungen", True)
    b.p(
        "Das Vorlesen und die neutrale Bitte um einen Beleg sind keine Hilfe. Ein Hinweis auf eine Fundstelle ist Hilfe. Erstversuch davor abschließen, bei fehlender Antwort O. Folgecode und Art der Hilfe getrennt notieren. Wird vor einem eigenen Versuch eingegriffen, dies als Protokollabweichung ausweisen und den unbeeinflussten Versuch als NV behandeln.",
        size=11,
    )
    b.p(
        "Das standardmäßige Bereitstellen beider Objekte für B2 ist für alle gleich und keine Hilfe. B2 bleibt nach gescheitertem B1 bewertbar. Fehlzuschreibung nur bei einer ausdrücklich falschen Zuordnung markieren. Eine verpasste Verbindung betrifft B1 mit F oder O. Sonst NA verwenden, wenn das Merkmal nicht gefragt war.",
        size=11,
    )
    b.p("Hypothetisches Beispiel, keine Beobachtung", True)
    b.p(
        "Wenn jemand das Konzert über Basel öffnet und dann beiden Ortsfeldern die Kennung zuschreibt, gilt B1 = REG/K, Verbindung verpasst = nein. B2 = REG/F, Fehlzuschreibung = ja. Beide Bewertungen bleiben getrennt.",
        size=11,
    )

    b.page("Vergleich der Ansichten")
    b.p("Beobachtungseinheit", True)
    b.p(
        "Die Einheit ist der erste Versuch einer Person für eine Aufgabe in einem Fall unter einer Ansicht und an einer Position. B1 und B2 sind zwei Ergebnisse desselben Falls. Zwei Objekte im Basler Paar ergeben keine zwei unabhängigen Fälle.",
        size=11,
    )
    b.p("Vergleichseinheit", True)
    b.p(
        "Je Aufgabe A und B bei unterschiedlichen Personen vergleichen. Nach Fall und erster oder zweiter Position aufschlüsseln. Die Messungen innerhalb einer Person hängen zusammen. Beim Wechsel ändern sich Fall und Ansicht zugleich. Eine Differenz zwischen den beiden Antworten derselben Person ist daher kein gepaarter Effekt der Ansicht.",
        size=11,
    )
    b.p("Auswertung", True)
    b.p(
        "Je Gruppe die Zahl der zugewiesenen, vorgelegten und ausführbaren Versuche berichten. K, F und O sowie den Anteil K an REG und STOP vor Hilfe zeigen. Fehlzuschreibungen und verpasste Verbindungen gesondert ausweisen. B1 und B2 zusätzlich kreuzen. Bei fehlender Teilaufgabe den Ausfall zeigen und das andere Ergebnis erhalten. Leere Nenner bleiben offen.",
        size=11,
    )
    b.p("Schritte zählen", True)
    b.p(
        "Eine bewusst ausgelöste Änderung zählt als Schritt, etwa Öffnen oder Schließen einer Zeile, Ebenenwechsel, Objektwechsel oder Zurückgehen. Maus, Touch und Tastatur zählen gleich. Scrollen, Fokuswechsel und Aktionen der Moderation nicht mitzählen. Ist die Antwort sofort erkennbar, sind null Schritte möglich. Fehlenden Beleg als fehlend eintragen.",
        size=11,
    )
    b.p("Auswahl erfolgreicher Versuche", True)
    b.p(
        "Die Schrittzahl bis zur richtigen Antwort wie geplant nur für korrekte Erstversuche vergleichen. Daneben die Erfolgsquote und die Schritte bis zum Ende für alle ausführbaren Versuche nach K, F und O berichten. Abbrüche separat zeigen. Ein kurzer erfolgloser Weg ist kein Erfolg. Wenige erfolgreiche Fälle können den Vergleich zugunsten einer Ansicht verzerren.",
        size=11,
    )
    b.p(
        "Keine Rangfolge aus der Schrittzahl allein ableiten. Bei abweichenden Erfolgsquoten, Hilfen oder Ausfällen die Unterschiede getrennt darstellen. Wiederholungen und Antworten nach Hilfen nur ergänzend beschreiben.",
        size=11,
    )
    b.c.save()


def build(out):
    if len(set(SLOTS)) != 12:
        raise ValueError("Incomplete schedule")
    for pos in (0, 2):
        cells = Counter((s[pos], s[pos + 1]) for s in SLOTS)
        if len(cells) != 6 or set(cells.values()) != {2}:
            raise ValueError("Unbalanced period")
    out.mkdir(parents=True, exist_ok=True)
    for name, make, count in [
        ("guide", guide, 3),
        ("sheet", sheet, 9),
        ("key", key, 3),
    ]:
        path = out / f"{name}.pdf"
        if path.exists():
            raise FileExistsError(
                "Use a fresh output directory to protect completed forms"
            )
        make(path)
        doc = PdfReader(path)
        if len(doc.pages) != count:
            raise ValueError(name)
        if name == "sheet":
            fields = doc.get_fields()
            widgets = [ref.get_object() for pg in doc.pages for ref in pg["/Annots"]]
            if len(fields) != len(widgets) or any(f.get("/V") for f in widgets):
                raise ValueError("Repeated or nonempty form field")
            print(len(fields), "unique blank fields")
        if name == "guide" and len(doc.pages[1]["/Annots"]) != 24:
            raise ValueError("Missing assignment links")
        print(name, len(doc.pages), "pages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    build(parser.parse_args().out)
