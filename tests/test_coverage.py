import csv
import io
import json

from tactibench import api, coverage
from tactibench.corpus import check

MATRIX = coverage.build()
ROWS = {r["pattern_id"]: r for r in MATRIX["rows"]}


def test_one_row_per_entry_with_every_column():
    assert len(ROWS) == len(check().entries) == 60
    names = [name for name, _ in coverage.COLUMNS]
    assert all(list(r) == names for r in MATRIX["rows"])


def test_files_on_disk_are_current():
    assert not coverage.stale()


def test_conflict_groups_make_the_distinct_tactics():
    groups = {r["conflict_group"] for r in ROWS.values() if r["conflict_group"]}
    alone = sum(r["conflict_group"] is None for r in ROWS.values())
    assert len(groups) + alone == 40
    cross = {p for p, r in ROWS.items() if r["conflict_group"] == ROWS["cross_sb"]["conflict_group"]}
    assert cross == {"cross_sb", "cross_opta", "cross_wyscout", "cross_event_based", "cross_tracking_based"}


def test_only_tier_a_has_held_out_scores():
    scored = {p for p, r in ROWS.items() if r["held_out"]}
    assert scored == {p for p, r in ROWS.items() if r["tier"] == "A"}
    assert set(ROWS["through_ball"]["held_out"]) == {"test", "euro2020"}


def test_unrun_entries_say_why():
    for r in ROWS.values():
        if r["query_status"] != "executed":
            assert r["evidence"] == ["none"] and r["gap"] and r["evaluator"] is None
        else:
            assert r["gap"] is None and r["evaluated_on"]


def test_reads_the_right_data():
    assert ROWS["high_press"]["primitives"] == ["tracking"]
    assert ROWS["wall_pass"]["primitives"] == ["event"]
    assert {p for p, r in ROWS.items() if r["needs_360"]} == {"through_ball", "through_ball_opta", "through_pass_wyscout"}
    assert ROWS["counterpress"]["provider_definition"] and not ROWS["counterpress"]["own_thresholds"]
    assert ROWS["wall_pass"]["own_thresholds"]


def test_totals_add_up():
    t = MATRIX["totals"]
    assert sum(sum(v.values()) for v in t["tier_by_availability"].values()) == 60
    assert sum(t["query_status"].values()) == 60
    assert t["review_clips"] == 98
    assert t["phrasings"] == sum(r["phrasings"] for r in ROWS.values())


def test_csv_matches_json():
    as_json, as_csv = coverage.render(MATRIX)
    table = list(csv.DictReader(io.StringIO(as_csv)))
    assert len(table) == 60
    assert json.loads(as_json)["rows"][0]["pattern_id"] == table[0]["pattern_id"]
    tb = next(r for r in table if r["pattern_id"] == "through_ball")
    assert tb["needs_360"] == "yes" and "test P" in tb["held_out"]


def test_api_serves_and_filters_it():
    status, body = api.handle("GET", "/api/coverage")
    assert status == 200 and body["count"] == 60
    _, tier_a = api.handle("GET", "/api/coverage?tier=A")
    assert tier_a["count"] == 8
    _, none = api.handle("GET", "/api/coverage?evidence=none")
    assert none["count"] == MATRIX["totals"]["evidence"]["none"]
