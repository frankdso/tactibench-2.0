import copy
import json

import pytest
from pydantic import ValidationError

from tactibench.corpus import CORPUS, check
from tactibench.models import Entry

GOOD = json.loads((CORPUS / "entries" / "counterpress.json").read_text())


def entry(**changes):
    data = copy.deepcopy(GOOD)
    for path, value in changes.items():
        *parents, last = path.split("__")
        target = data
        for key in parents:
            target = target[int(key)] if key.isdigit() else target[key]
        target[last] = value
    return data


def fails(data, words):
    with pytest.raises(ValidationError) as error:
        Entry.model_validate(data)
    assert words in str(error.value)


def test_real_corpus_has_no_errors():
    report = check()
    assert report.errors == []
    assert len(report.entries) >= 4


def test_good_entry_passes():
    Entry.model_validate(GOOD)


def test_metres_with_statsbomb_coordinates():
    data = entry()
    data["definition"]["thresholds"].append({"name": "gap", "comparator": "lte", "value": 10, "unit": "metres"})
    data["query"]["logic"]["conditions"].append("dist(p, t) <= gap")
    fails(data, "distances should be in sb_units")


def test_threshold_out_of_range():
    data = entry()
    data["definition"]["thresholds"][0]["value"] = 5000
    fails(data, "outside")


def test_unused_threshold():
    data = entry()
    data["query"]["logic"]["conditions"] = []
    fails(data, "isn't used in any query condition")


def test_tier_a_query_cannot_read_the_flag():
    data = entry()
    data["query"]["logic"]["steps"][1]["match"]["counterpress"] = True
    fails(data, "reads the provider flag")


def test_pattern_name_alone_is_not_a_leak():
    assert GOOD["query"]["pitchql"].startswith("PATTERN counterpress")
    Entry.model_validate(GOOD)


def test_tier_a_needs_competitions():
    fails(entry(evidence__competitions=[]), "competitions")


def test_cited_phrasing_needs_citation():
    data = entry()
    data["phrasings"][1]["origin"] = "cited"
    fails(data, "has no citation")


def test_needs_two_registers():
    data = entry()
    for p in data["phrasings"]:
        p["source_register"] = "coaching"
    fails(data, "2 different registers")


def test_reviewed_entry_needs_audited_phrasings():
    data = entry(review__status="reviewed", review__reviewers=["francis"])
    fails(data, "isn't audited")

    for p in data["phrasings"]:
        if p.get("origin") != "cited":
            p["audit"] = {"checked_by": "khush", "same_meaning": True}
    Entry.model_validate(data)


def test_arrow_must_start_at_its_marker():
    data = entry()
    data["sketch"]["arrows"][0]["from"] = {"x": 0.1, "y": 0.1}
    fails(data, "doesn't start at")
