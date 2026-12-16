from types import SimpleNamespace

import pytest

from tactibench import validation


def t(value, unit):
    return SimpleNamespace(value=value, unit=unit)


@pytest.mark.parametrize("value,unit,text", [
    (10, "seconds", "within 10 seconds"),
    (4, "count", "four or more passes"),
    (0.25, "fraction", "cuts the distance by a quarter"),
    (0.25, "fraction", "no more than 75% as far"),
    (40, "sb_units", "ends inside our own third"),
    (80, "sb_units", "in the final third"),
    (80.4, "sb_units", "at x 80.4 or more"),
])
def test_stated_finds_a_threshold(value, unit, text):
    assert validation.stated(t(value, unit), text)


@pytest.mark.parametrize("value,unit,text", [
    (10, "seconds", "within 100 seconds"),
    (4, "count", "a 4.5 metre gap"),
    (22, "sb_units", "near the box"),
])
def test_stated_misses_what_is_not_there(value, unit, text):
    assert not validation.stated(t(value, unit), text)


def test_report_has_its_sections_and_is_current():
    report = validation.build()
    ids = [s["id"] for s in report["sections"]]
    assert ids[0] == "summary" and "rules" in ids
    assert not validation.stale()
