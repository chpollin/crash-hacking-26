"""Observed S3 groups from the 8 December export, grouped by source value."""

from analysis.place_coverage import summarise


def test_reversal_and_loss_use_distinct_populations():
    museum = "Volkskundemuseum Wien"
    library = "Wienbibliothek im Rathaus"
    groups = [
        (museum, "spatial", "Galizien", "withheld", False, "no_id", 797),
        (library, "spatial", "Galizien", "same", False, "disputed", 11),
        (library, "spatial", "Galizien", "withheld", False, "no_id", 1),
        (museum, "spatial", "Oberösterreich", "withheld", True, "no_id", 37),
        (library, "spatial", "Oberösterreich", "different", True, "disputed", 13),
        (museum, "spatial", "[Bukowina?]", "withheld", False, "no_id", 6),
        (
            "WIFAR - Wiener Filmarchiv der Arbeiterbewegung",
            "spatial",
            "Erde",
            "unlinked",
            False,
            "no_id",
            89,
        ),
    ]
    rows = {
        (r["scope"], r["provider"], r["label"]): r
        for r in summarise({"groups": groups})
    }
    region = rows["region", "", "Galizien"]
    assert (region["withheld"], region["before"]) == (798, 809)
    assert rows["region-provider", library, "Galizien"]["withheld"] == 1
    paired = rows["region", "", "Oberösterreich"]
    assert paired["kept"] == paired["different"] == paired["switch_common"] == 13
    assert paired["switch_withheld"] == 37
    assert ("region", "", "Bukowina") not in rows
    assert rows["sensitivity", "", "Bukowina"]["before"] == 6
    earth = rows["region", "", "Erde"]
    assert earth["already_open"] == 89
    assert earth["before"] == earth["withheld"] == 0
