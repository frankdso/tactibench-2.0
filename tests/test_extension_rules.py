"""Synthetic cases for the gold definitions and their Python reference rules."""

import pytest

from tactibench.extension_rules import RULES


def event(kind, *, start=None, end=None, position=None, play=None, pressure=False, **attributes):
    details = {key: {"name": value} if isinstance(value, str) else value
               for key, value in attributes.items()}
    result = {"id": "candidate", "type": {"name": kind}, kind.lower(): details}
    if start is not None:
        result["location"] = start
    if end is not None:
        details["end_location"] = end
    if position is not None:
        result["position"] = {"name": position}
    if play is not None:
        result["play_pattern"] = {"name": play}
    if pressure:
        result["under_pressure"] = True
    return result


# Each expected value comes from the written benchmark definition.
CASES = {
    "direct_free_kick_on_target": [
        ("scored", True, event("Shot", type="Free Kick", outcome="Goal")),
        ("regular-save", True, event("Shot", type="Free Kick", outcome="Saved")),
        ("saved-off-target", False, event("Shot", type="Free Kick", outcome="Saved Off T")),
        ("saved-to-post", False, event("Shot", type="Free Kick", outcome="Saved To Post")),
        ("open-play-goal", False, event("Shot", type="Open Play", outcome="Goal")),
    ],
    "headed_shot_from_corner": [
        ("corner-header", True, event("Shot", play="From Corner", body_part="Head", outcome="Blocked")),
        ("corner-volley", False, event("Shot", play="From Corner", body_part="Left Foot")),
        ("free-kick-header", False, event("Shot", play="From Free Kick", body_part="Head")),
    ],
    "blocked_open_play_box_shot": [
        ("inside", True, event("Shot", start=[110, 40], type="Open Play", outcome="Blocked")),
        ("on-both-edges", True, event("Shot", start=[102, 18], type="Open Play", outcome="Blocked")),
        ("just-outside", False, event("Shot", start=[101.9, 18], type="Open Play", outcome="Blocked")),
        ("scored", False, event("Shot", start=[110, 40], type="Open Play", outcome="Goal")),
        ("set-piece", False, event("Shot", start=[110, 40], type="Free Kick", outcome="Blocked")),
    ],
    "aerial_clearance": [
        ("won", True, event("Clearance", aerial_won=True)),
        ("not-won", False, event("Clearance", aerial_won=False)),
        ("unrecorded", False, event("Clearance", body_part="Head")),
    ],
    "goal_saving_block": [
        ("save-block", True, event("Block", save_block=True)),
        ("ordinary-block", False, event("Block")),
        ("not-a-block", False, event("Clearance", save_block=True)),
    ],
    "carry_into_penalty_area": [
        ("entered", True, event("Carry", start=[99, 40], end=[108, 40])),
        ("to-boundary", True, event("Carry", start=[99, 62], end=[102, 62])),
        ("just-wide", False, event("Carry", start=[99, 62.1], end=[102, 62.1])),
        ("already-inside", False, event("Carry", start=[102, 40], end=[108, 40])),
        ("missing-start", False, event("Carry", end=[108, 40])),
    ],
    "carry_across_halfway": [
        ("crossed", True, event("Carry", start=[59.9, 40], end=[60.1, 40])),
        ("start-on-line", False, event("Carry", start=[60, 40], end=[63, 40])),
        ("end-on-line", False, event("Carry", start=[59, 40], end=[60, 40])),
    ],
    "completed_keeper_throw": [
        ("completed", True, event("Pass", position="Goalkeeper", body_part="Keeper Arm")),
        ("incomplete", False, event("Pass", position="Goalkeeper", body_part="Keeper Arm", outcome="Incomplete")),
        ("kick", False, event("Pass", position="Goalkeeper", body_part="Right Foot")),
        ("no-keeper-position", False, event("Pass", body_part="Keeper Arm")),
    ],
    "goal_kick_beyond_halfway": [
        ("incomplete-beyond", True, event("Pass", type="Goal Kick", end=[60.1, 40], outcome="Incomplete")),
        ("on-line", False, event("Pass", type="Goal Kick", end=[60, 40])),
        ("ordinary-pass", False, event("Pass", end=[80, 40])),
    ],
    "retained_backward_throw_in": [
        ("backward", True, event("Pass", type="Throw-in", start=[55, 1], end=[54.9, 5])),
        ("level", False, event("Pass", type="Throw-in", start=[55, 1], end=[55, 5])),
        ("incomplete-backward", False, event("Pass", type="Throw-in", start=[55, 1], end=[54, 5], outcome="Incomplete")),
    ],
    "forward_interception_pass": [
        ("forward", True, event("Pass", type="Interception", start=[40, 20], end=[40.1, 20])),
        ("level", False, event("Pass", type="Interception", start=[40, 20], end=[40, 22])),
        ("other-type", False, event("Pass", type="Recovery", start=[40, 20], end=[50, 20])),
        ("incomplete", False, event("Pass", type="Interception", start=[40, 20], end=[50, 20], outcome="Incomplete")),
    ],
    "pressured_retention_backpass": [
        ("matched", True, event("Pass", start=[40, 20], end=[39, 20], pressure=True)),
        ("level", False, event("Pass", start=[40, 20], end=[40, 21], pressure=True)),
        ("unpressured", False, event("Pass", start=[40, 20], end=[39, 20])),
        ("restart", False, event("Pass", type="Free Kick", start=[40, 20], end=[39, 20], pressure=True)),
        ("incomplete", False, event("Pass", start=[40, 20], end=[39, 20], pressure=True, outcome="Incomplete")),
    ],
    "ground_pass_into_penalty_area": [
        ("completed", True, event("Pass", start=[99, 40], end=[108, 40], height="Ground Pass")),
        ("to-boundary", True, event("Pass", start=[101.9, 18], end=[102, 18], height="Ground Pass")),
        ("low-but-not-ground", False, event("Pass", start=[99, 40], end=[108, 40], height="Low Pass")),
        ("already-inside", False, event("Pass", start=[102, 40], end=[108, 40], height="Ground Pass")),
        ("incomplete", False, event("Pass", start=[99, 40], end=[108, 40], height="Ground Pass", outcome="Incomplete")),
    ],
    "dummy_pass_retained": [
        ("complete-dummy", True, event("Pass", body_part="No Touch")),
        ("incomplete-dummy", False, event("Pass", body_part="No Touch", outcome="Incomplete")),
        ("ordinary-pass", False, event("Pass", body_part="Left Foot")),
    ],
    "completed_inswinging_corner": [
        ("inswing", True, event("Pass", type="Corner", technique="Inswinging")),
        ("outswing", False, event("Pass", type="Corner", technique="Outswinging")),
        ("unknown-outcome", False, event("Pass", type="Corner", technique="Inswinging", outcome="Unknown")),
        ("different-restart", False, event("Pass", type="Free Kick", technique="Inswinging")),
    ],
}


def test_boundary_cases_cover_every_new_rule():
    assert set(CASES) == set(RULES)


@pytest.mark.parametrize(
    "pattern,expected,candidate",
    [pytest.param(pattern, expected, candidate, id=f"{pattern}-{case}")
     for pattern, cases in CASES.items() for case, expected, candidate in cases],
)
def test_reference_rule_matches_expected_result(pattern, expected, candidate):
    rule, _ = RULES[pattern]
    assert rule([candidate]) == ({"candidate"} if expected else set())
