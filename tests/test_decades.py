"""Source projections from S3 on 8 December 2026."""

from analysis.decades import PAIR, period, totals


def test_removing_providers_changes_both_counts():
    rows = [
        dict(provider="Wienbibliothek im Rathaus", records=17921, place=15302),
        dict(provider="Wien Museum", records=16326, place=13414),
        dict(provider="Volkskundemuseum Wien", records=1785, place=1749),
    ]
    assert totals(rows, PAIR) == {"records": 1785, "place": 1749}
    assert period({"kp:begin": 1915, "kp:end": 1915}) == 1910
    assert period({}) == 0
