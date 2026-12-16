import json

from tactibench import api, card, coverage

CARD = card.build()
SECTIONS = {s["id"]: s for s in CARD["sections"]}


def test_file_on_disk_is_current():
    assert not card.stale()


def test_sections_are_unique_and_filled():
    assert len(SECTIONS) == len(CARD["sections"])
    for s in CARD["sections"]:
        assert any(s.get(k) for k in ("facts", "paragraphs", "lists", "table")), s["id"]


def test_no_unfilled_placeholders():
    text = json.dumps(CARD)
    for word in ("{entries}", "{runs}", "{clips}", "{phrasings}", "{cited}", "{own}"):
        assert word not in text


def test_numbers_agree_with_the_coverage_matrix():
    totals = coverage.build()["totals"]
    facts = dict(SECTIONS["glance"]["facts"])
    assert facts["Entries"].startswith("60 (40 distinct tactics")
    assert f"{totals['query_status']['executed']} run" in facts["Queries"]
    assert f"{totals['phrasings_audited']} audited" in facts["Phrasings"]


def test_tier_a_table_has_every_tier_a_entry():
    rows = SECTIONS["tier_a"]["table"]["rows"]
    assert len(rows) == 8
    assert all("/" in cell for row in rows for cell in row[1:])


def test_limits_are_honest_about_review():
    items = " ".join(SECTIONS["limits"]["lists"][0]["items"])
    assert "No human has labelled a review clip yet (98 are waiting)" in items
    assert "picked by us, not held out" in items


def test_api_serves_it():
    status, body = api.handle("GET", "/api/card")
    assert status == 200 and body["name"] == "TactiBench"
