"""Tier B rules on StatsBomb events, for patterns no provider labels.

StatsBomb gives every location in the acting team's own frame (attacking towards x = 120),
so an opponent's location is flipped before comparing it with ours.
"""

import json
from datetime import datetime, timezone
from math import hypot

from .contested import in_penalty_area, possession_starts, turnovers
from .corpus import CORPUS, ROOT
from .detectors import by_possession, team
from .extension_rules import RULES as EXTENSION_RULES
from .splits import match_ids
from .statsbomb import clock, events, name

OUT = ROOT / "results" / "events"
EVALUATOR = "tactibench/event_rules.py (handwritten reference rule on StatsBomb events, not a PitchQL compiler)"
SET_PIECES = {"Corner", "Free Kick", "Goal Kick", "Kick Off", "Throw-in"}


RELEASES = {"Pass", "Clearance", "Shot", "Dispossessed", "Miscontrol"}


def flip(location):
    return 120 - location[0], 80 - location[1]


def completed(e):
    return name(e, "pass", "outcome") is None


def recipient(e):
    return e.get("pass", {}).get("recipient", {}).get("id")


def player(e):
    return e.get("player", {}).get("id")


def to_goal(x, y):
    return hypot(120 - x, 40 - y)


def released_by(who):
    """True once `who` has let the ball go: passed, cleared, shot or been dispossessed."""
    return lambda later: player(later) == who and later["type"]["name"] in RELEASES


def pressed_after(evs, i, max_delay, spot, radius, target, by_id, until=None):
    """Did the other team press player `target` within radius of spot (acting team's frame), within max_delay?

    StatsBomb links each Pressure to the events of the player being pressed, so the pressure must be on
    that player, not just near the spot. `until` stops the search when the player has let the ball go.
    """
    e = evs[i]
    spot = flip(spot)
    for later in evs[i + 1:]:
        if later["period"] != e["period"] or clock(later) - clock(e) > max_delay:
            return False
        if until and until(later):
            return False
        if later["type"]["name"] != "Pressure" or team(later) == team(e):
            continue
        on = {player(by_id[r]) for r in later.get("related_events", []) if r in by_id}
        if target in on and hypot(later["location"][0] - spot[0], later["location"][1] - spot[1]) <= radius:
            return True
    return False


# --- pressing ----------------------------------------------------------------

def press_backpass(evs, min_backward=5, own_half_x=60, max_delay=3, pressure_radius=8):
    by_id = {x["id"]: x for x in evs}
    found = set()
    for i, e in enumerate(evs):
        if e["type"]["name"] != "Pass" or not completed(e) or name(e, "pass", "type") in SET_PIECES:
            continue
        (sx, _), end = e["location"], e["pass"]["end_location"]
        if (sx < own_half_x and end[0] <= sx - min_backward
                and pressed_after(evs, i, max_delay, end, pressure_radius, recipient(e), by_id,
                                  until=released_by(recipient(e)))):
            found.add(e["id"])
    return found


def press_goalkeeper(evs, max_delay=2, pressure_radius=10):
    by_id = {x["id"]: x for x in evs}
    found = set()
    for i, e in enumerate(evs):
        if name(e, "position") != "Goalkeeper" or e["type"]["name"] != "Ball Receipt*":
            continue
        # a completed receipt by the keeper of the team in possession
        if name(e, "ball_receipt", "outcome") is not None or team(e) != e["possession_team"]["name"]:
            continue
        if e["possession"] in found:
            continue
        if pressed_after(evs, i, max_delay, e["location"], pressure_radius, player(e), by_id,
                         until=released_by(player(e))):
            found.add(e["possession"])
    return found


# --- transitions -------------------------------------------------------------

def arrival(e):
    """When a pass or carry gets to its end point: its start time plus StatsBomb's duration."""
    return clock(e) + (e.get("duration") or 0)


def after_regain(evs, max_time, test):
    found = set()
    for possession, first, own in possession_starts(evs):
        deadline = clock(first) + max_time
        for e in own:
            if e["period"] != first["period"] or clock(e) > deadline:
                break
            if test(e, deadline):
                found.add(possession)
                break
    return found


def regain_shot(evs, max_time=10):
    return after_regain(evs, max_time, lambda e, deadline: e["type"]["name"] == "Shot")


def regain_box_entry(evs, max_time=10):
    def enters(e, deadline):
        if in_penalty_area(*e["location"][:2]):
            return True
        end = e.get("pass", {}).get("end_location") if completed(e) else None
        end = end or e.get("carry", {}).get("end_location")
        # a pass or carry only counts if it gets there in time, not just starts in time
        return bool(end and in_penalty_area(*end[:2]) and arrival(e) <= deadline)
    return after_regain(evs, max_time, enters)


def tactical_foul(evs, max_delay=5, min_foul_x=40):
    # fouls where the referee played advantage didn't stop anything, so they don't count
    fouls = [(team(e), e["period"], clock(e), e["location"][0]) for e in evs
             if e["type"]["name"] == "Foul Committed" and not e.get("foul_committed", {}).get("advantage")]
    found = set()
    for loser, period, t, back in turnovers(evs):
        # the foul has to come while the other side still has the ball
        last = t + max_delay if back is None else min(t + max_delay, t + back)
        if any(who == loser and p == period and t < s <= last and x >= min_foul_x for who, p, s, x in fouls):
            found.add((loser, period, t))
    return found


# --- passing combinations ----------------------------------------------------

def pass_pairs(evs):
    """Consecutive open-play passes by the same team in the same possession and period."""
    for group in by_possession(evs).values():
        passes = [e for e in group if e["type"]["name"] == "Pass"]
        for first, second in zip(passes, passes[1:]):
            if (team(first) == team(second) and first["period"] == second["period"]
                    and completed(first) and completed(second)
                    and name(first, "pass", "type") not in SET_PIECES):
                yield first, second


def carried(evs, first, second, who):
    """How far `who` carried the ball between the two passes (StatsBomb units)."""
    total = 0.0
    for e in evs:
        if e["type"]["name"] == "Carry" and player(e) == who and clock(first) <= clock(e) <= clock(second) \
                and e["period"] == first["period"]:
            (x1, y1), (x2, y2) = e["location"][:2], e["carry"]["end_location"][:2]
            total += hypot(x2 - x1, y2 - y1)
    return total


def wall_pass(evs, max_return_time=3, min_gain=5):
    # A passes to B, B returns it forward to A, and A collects it at least min_gain further up
    found = set()
    for first, second in pass_pairs(evs):
        end = second["pass"]["end_location"]
        if (player(second) == recipient(first) and recipient(second) == player(first)
                and clock(second) - clock(first) <= max_return_time
                and end[0] > second["location"][0]
                and end[0] >= first["location"][0] + min_gain):
            found.add(first["id"])
    return found


def third_man(evs, max_layoff_time=1.5, min_gain=15, min_forward=5, max_layoff_carry=2):
    # A finds B, B lays it off first time (no real carry), and the ball goes forward to a third player C
    found = set()
    for first, second in pass_pairs(evs):
        end = second["pass"]["end_location"]
        if (player(second) == recipient(first) and recipient(second) not in (None, player(first))
                and clock(second) - clock(first) <= max_layoff_time
                and end[0] >= second["location"][0] + min_forward
                and end[0] >= first["location"][0] + min_gain
                and carried(evs, first, second, player(second)) <= max_layoff_carry):
            found.add(first["id"])
    return found


def short_goal_kick(evs, max_end_x=40):
    return {e["id"] for e in evs if name(e, "pass", "type") == "Goal Kick" and e["pass"]["end_location"][0] < max_end_x}


def long_ball_direct(evs, max_start_x=40, min_end_x=80):
    return {e["id"] for e in evs
            if e["type"]["name"] == "Pass" and name(e, "pass", "type") not in SET_PIECES
            and e["location"][0] < max_start_x and e["pass"]["end_location"][0] >= min_end_x}


def final_third_entry(evs, final_third_x=80):
    found = set()
    for e in evs:
        kind = e["type"]["name"]
        if kind == "Pass" and completed(e) and name(e, "pass", "type") not in SET_PIECES:
            end = e["pass"]["end_location"]
        elif kind == "Carry":
            end = e["carry"]["end_location"]
        else:
            continue
        if e["location"][0] < final_third_x <= end[0]:
            found.add(e["id"])
    return found


def short_corner(evs, max_length=20):
    return {e["id"] for e in evs if name(e, "pass", "type") == "Corner" and e["pass"]["length"] <= max_length}


# --- other -------------------------------------------------------------------

def long_throw_into_box(evs, min_length=20):
    return {e["id"] for e in evs
            if name(e, "pass", "type") == "Throw-in" and e["pass"]["length"] >= min_length
            and in_penalty_area(*e["pass"]["end_location"][:2])}


def progressive_carry(evs, min_gain=10, min_end_x=60):
    found = set()
    for e in evs:
        if e["type"]["name"] != "Carry":
            continue
        start, end = e["location"], e["carry"]["end_location"]
        if end[0] >= min_end_x and to_goal(*start) - to_goal(*end) >= min_gain:
            found.add(e["id"])
    return found


def take_on_final_third(evs, final_third_x=80):
    return {e["id"] for e in evs
            if e["type"]["name"] == "Dribble" and name(e, "dribble", "outcome") == "Complete"
            and e["location"][0] >= final_third_x}


# pattern -> (rule, what one hit is)
RULES = {
    "press_backpass": (press_backpass, "pass"),
    "press_goalkeeper": (press_goalkeeper, "possession"),
    "regain_shot": (regain_shot, "possession"),
    "regain_box_entry": (regain_box_entry, "possession"),
    "tactical_foul": (tactical_foul, "turnover"),
    "wall_pass": (wall_pass, "pass"),
    "third_man": (third_man, "pass"),
    "short_goal_kick": (short_goal_kick, "pass"),
    "long_ball_direct": (long_ball_direct, "pass"),
    "final_third_entry": (final_third_entry, "pass or carry"),
    "short_corner": (short_corner, "pass"),
    "long_throw_into_box": (long_throw_into_box, "pass"),
    "progressive_carry": (progressive_carry, "carry"),
    "take_on_final_third": (take_on_final_third, "dribble"),
    **EXTENSION_RULES,
}


def count(split="dev"):
    ids = match_ids(split)
    totals = {p: 0 for p in RULES}
    for match_id in ids:
        evs = events(match_id)
        for pattern, (rule, _) in RULES.items():
            totals[pattern] += len(rule(evs))
    return {"split": split, "matches": len(ids),
            "patterns": {p: {"hits": n, "per_match": round(n / len(ids), 1), "unit": RULES[p][1]}
                         for p, n in totals.items()}}


def save(report):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{report['split']}.json"
    path.write_text(json.dumps({**report, "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                               indent=2) + "\n")
    return path


def record(report, path):
    for pattern, row in report["patterns"].items():
        entry_path = CORPUS / "entries" / f"{pattern}.json"
        if not entry_path.exists():
            continue
        entry = json.loads(entry_path.read_text())
        entry["query"]["status"] = "executed"
        entry["query"]["evaluator"] = EVALUATOR
        entry["evidence"]["hits"] = {"split": report["split"], "matches": report["matches"], "count": row["hits"],
                                     "unit": row["unit"], "results_file": str(path.relative_to(ROOT))}
        entry_path.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
