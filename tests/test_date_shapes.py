"""Wordings copied from the S3 graph of 8 December 2026."""

from collections import Counter

from analysis.date_shapes import export, years_of


def span(original, begin, end):
    return {"kp:original": original, "kp:begin": begin, "kp:end": end}


def test_a_date_keeps_the_years_it_writes():
    assert years_of("range", span("1590-1867", 1867, 1867)) == (1590, 1867)
    assert years_of("range", span("18. Jh.", 1701, 1800)) == (1701, 1800)
    assert years_of("approximate", span("um 1900", 1900, 1900)) == (1900, 1900)
    assert years_of("approximate", span("um 1870-1880", 1870, 1880)) == (1870, 1880)
    assert years_of("none", None) == (0, 0)


def test_houses_add_up_to_the_whole():
    dates = Counter(
        {
            ("albertina", "range", 1701, 1800): 40,
            ("wien-museum", "range", 1701, 1800): 2,
            ("wien-museum", "none", 0, 0): 5,
        }
    )
    words = Counter({("albertina", "range", 1701, 1800, "18. Jh."): 40})
    names = {"albertina": "Albertina", "wien-museum": "Wien Museum"}
    whole, *houses = export(dates, words, names)["houses"]
    assert whole["records"] == sum(house["records"] for house in houses) == 47
    assert whole["dates"][0] == [2, 1701, 1800, 42]
    assert houses[0]["words"] == {"2|1701|1800": [("18. Jh.", 40)]}
    assert houses[1]["words"] == {}
