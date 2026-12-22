"""Labels copied from the S3 records of Albertina and MAK, 8 December 2026."""

from analysis.date_readings import ends_in_death_year, life_dates, maker_roles


def test_life_dates_come_from_label_or_biography():
    label = "Christian von Mechel, Basel 1737 - 1817 Berlin, Kupferstecher, Verleger"
    assert life_dates(label, None) == (1737, 1817)
    raphael = {"biographicalInformation": ["Urbino 1483 - 1520 Rom"]}
    assert life_dates("Raffaello Santi", raphael) == (1483, 1520)
    assert life_dates("unbestimmt", None) is None


def test_a_maker_label_can_state_the_role_of_the_date():
    label = "Joseph Ulrich Danhauser (Entwurf: Wien, 1814-1829)"
    assert maker_roles(label) == [("Entwurf", 1814, 1829)]


def test_a_range_ending_in_the_makers_death_year_is_found():
    bartolozzi, borromini = (1728, 1815), (1599, 1667)
    ranges = [
        ("Albertina", 1748, 1815, [bartolozzi]),
        ("Albertina", 1653, 1657, [borromini]),
    ]
    assert ends_in_death_year(ranges, [[bartolozzi], [borromini]]) == 1
