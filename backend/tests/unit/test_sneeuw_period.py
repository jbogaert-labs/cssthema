"""Plugin Sneeuw: de periode die elk jaar terugkomt en het script met de instellingen."""

from datetime import date

from cssthema.services import sneeuw


def test_valid_day_accepts_leap_day_and_refuses_nonsense() -> None:
    assert sneeuw.valid_day("02-29")
    assert sneeuw.valid_day("12-01")
    for value in ("13-01", "02-30", "00-10", "1-01", "12-1", "aa-bb", ""):
        assert not sneeuw.valid_day(value), value


def test_period_within_one_year() -> None:
    assert sneeuw.in_period("06-01", "08-31", date(2026, 7, 15))
    assert sneeuw.in_period("06-01", "08-31", date(2026, 6, 1))
    assert sneeuw.in_period("06-01", "08-31", date(2026, 8, 31))
    assert not sneeuw.in_period("06-01", "08-31", date(2026, 9, 1))


def test_period_across_new_year() -> None:
    assert sneeuw.in_period("12-01", "02-29", date(2026, 12, 22))
    assert sneeuw.in_period("12-01", "02-29", date(2027, 1, 10))
    assert sneeuw.in_period("12-01", "02-29", date(2027, 2, 28))
    assert not sneeuw.in_period("12-01", "02-29", date(2027, 3, 1))
    assert not sneeuw.in_period("12-01", "02-29", date(2026, 11, 30))


def test_near_period_allows_one_day_for_time_zones() -> None:
    assert sneeuw.near_period("12-01", "02-28", date(2026, 11, 30))
    assert sneeuw.near_period("12-01", "02-28", date(2027, 3, 1))
    assert not sneeuw.near_period("12-01", "02-28", date(2027, 3, 2))


def test_setup_script_sets_the_settings_on_the_root() -> None:
    script = sneeuw.setup_script(sneeuw.Snow("wolk", True, "12-01", "02-29", 0.5))
    assert '"--winter-periode","\\"12-01 / 02-29\\""' in script
    assert '"--eff-winter-dichtheid","0.5"' in script
    assert '"--winter","auto"' in script
    assert "*/" not in script.split("\n", 1)[1]
