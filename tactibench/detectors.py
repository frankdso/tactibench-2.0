"""Rules that try to rebuild StatsBomb's flags from raw events.

None of these may read a label field (see flags.LABELS). tests/test_detectors.py
strips the labels and checks every detector still gives the same answer.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import hypot

from .statsbomb import clock, name

RESTART_PASSES = {"Corner", "Free Kick", "Goal Kick", "Kick Off", "Throw-in"}
RESTART_SHOTS = {"Corner", "Free Kick", "Penalty", "Kick Off"}


def team(e):
    return e.get("team", {}).get("name")


def is_restart(e):
    return name(e, "pass", "type") in RESTART_PASSES or name(e, "shot", "type") in RESTART_SHOTS


def gains_control(e):
    kind = e["type"]["name"]
    if kind == "Pass":
        return name(e, "pass", "outcome") is None
    if kind in ("Carry", "Shot"):
        return True
    if kind == "Dribble":
        return name(e, "dribble", "outcome") == "Complete"
    if kind == "Ball Receipt*":
        return name(e, "ball_receipt", "outcome") is None
    if kind == "Ball Recovery":
        return not e.get("ball_recovery", {}).get("recovery_failure")
    if kind == "Interception":
        return name(e, "interception", "outcome") in ("Won", "Success In Play", "Success To Team")
    return False


def by_possession(events):
    groups = defaultdict(list)
    for e in events:
        groups[e["possession"]].append(e)
    return groups


# --- counterpress -----------------------------------------------------------

PRESSING = {"Pressure", "Dribbled Past", "50/50", "Duel", "Block", "Interception", "Foul Committed"}


def counterpress(events, window=5.0):
    # when each team lost the ball: (period, seconds) of the opponent gaining control in open play
    lost = defaultdict(list)
    holder = None
    for e in events:
        if not gains_control(e):
            continue
        if holder is not None and team(e) != holder and not is_restart(e):
            lost[holder].append((e["period"], clock(e)))
        holder = team(e)
    for times in lost.values():
        times.sort()

    found = set()
    for e in events:
        # a one-touch interception is recorded as a Pass with type Interception
        interception_pass = name(e, "pass", "type") == "Interception"
        if e["type"]["name"] not in PRESSING and not interception_pass:
            continue
        if e.get("foul_committed", {}).get("offensive"):
            continue
        times = lost.get(team(e), [])
        now = (e["period"], clock(e))
        first = bisect_left(times, (now[0], now[1] - window))
        last = bisect_right(times, now)
        if last > first:
            found.add(e["id"])
    return found


# --- cross (Appendix 6 zones) -----------------------------------------------

def in_cross_origin(x, y):
    wide = abs(y - 40)
    if x >= 75 and wide >= 22:
        return True
    # the triangle beside the box: 10 units from the middle at the goal line, 22 at the edge of the box
    if x >= 102 and wide >= 10 + (120 - x) * 12 / 18:
        return True
    return False


def path_crosses_target(start, end, steps=60):
    near = 1 if start[1] > 40 else -1
    for i in range(steps + 1):
        t = i / steps
        x = start[0] + (end[0] - start[0]) * t
        y = start[1] + (end[1] - start[1]) * t
        if x >= 102 and (y - 40) * near <= 10:
            return True
    return False


def cross(events):
    found = set()
    for e in events:
        if e["type"]["name"] != "Pass" or name(e, "pass", "type") in RESTART_PASSES - {"Free Kick"}:
            continue
        start, end = e["location"], e["pass"]["end_location"]
        if in_cross_origin(*start) and path_crosses_target(start, end):
            found.add(e["id"])
    return found


# --- cutback (Appendix 5 zones) ---------------------------------------------

def cutback(events):
    found = set()
    for e in events:
        if e["type"]["name"] != "Pass" or name(e, "pass", "height") not in ("Ground Pass", "Low Pass"):
            continue
        (sx, sy), (ex, ey) = e["location"], e["pass"]["end_location"][:2]
        near = 1 if sy > 40 else -1
        in_a = sx >= 114 and abs(sy - 40) >= 10
        in_b = 102 <= ex < 114 and -10 <= (ey - 40) * near <= 22
        if in_a and in_b:
            found.add(e["id"])
    return found


# --- switch -----------------------------------------------------------------

def switch(events, min_lateral=40):
    return {
        e["id"] for e in events
        if e["type"]["name"] == "Pass" and abs(e["pass"]["end_location"][1] - e["location"][1]) >= min_lateral
    }


# --- shot assist ------------------------------------------------------------

TOUCHES = {"Pass", "Carry", "Dribble", "Shot", "Ball Receipt*", "Ball Recovery", "Interception",
           "Clearance", "Miscontrol", "Block", "Goal Keeper", "Shield"}


def shot_assist(events):
    found = set()
    for i, e in enumerate(events):
        if e["type"]["name"] != "Pass" or name(e, "pass", "outcome") is not None:
            continue
        recipient = e["pass"].get("recipient", {}).get("id")
        if recipient is None:
            continue
        for later in events[i + 1:]:
            if later["possession"] != e["possession"]:
                break
            if later["type"]["name"] not in TOUCHES:
                continue
            player = later.get("player", {}).get("id")
            if later["type"]["name"] == "Shot" and player == recipient:
                if name(later, "shot", "outcome") != "Goal":
                    found.add(e["id"])
                break
            if player != recipient:
                break
    return found


# --- counterattack (possessions) --------------------------------------------

ON_BALL = {"Pass", "Carry", "Dribble", "Shot", "Ball Receipt*", "Ball Recovery", "Interception", "Clearance",
           "Goal Keeper", "Duel", "50/50", "Miscontrol", "Dispossessed", "Shield"}


def moves(own):
    for e in own:
        kind = e["type"]["name"]
        if kind == "Pass":
            yield e["location"], e["pass"]["end_location"]
        elif kind == "Carry":
            yield e["location"], e["carry"]["end_location"]


def counterattack(events, max_start_x=80, min_directness=0.75, min_advance=18):
    found = set()
    previous_end = None
    for possession, evs in sorted(by_possession(events).items()):
        before, previous_end = previous_end, evs[-1]
        attacking = evs[0]["possession_team"]["name"]
        own = [e for e in evs if team(e) == attacking and e["type"]["name"] in ON_BALL and "location" in e]
        if not own or is_restart(own[0]) or own[0]["type"]["name"] == "Goal Keeper":
            continue
        # not an open-play turnover: our keeper had it, or the referee dropped the ball
        if before and (before["type"]["name"] == "Referee Ball-Drop"
                       or (before["type"]["name"] == "Goal Keeper" and team(before) == attacking)):
            continue
        start_x = own[0]["location"][0]
        if start_x >= max_start_x:
            continue

        forward = total = 0.0
        furthest = start_x
        for (x1, y1), (x2, y2, *_) in moves(own):
            forward += max(x2 - x1, 0)
            total += hypot(x2 - x1, y2 - y1)
            furthest = max(furthest, x2)
        if total > 0 and forward / total >= min_directness and furthest - start_x >= min_advance:
            found.add(possession)
    return found


# --- possession from a corner -----------------------------------------------

def corner_possession(events):
    found = set()
    for possession, evs in by_possession(events).items():
        attacking = evs[0]["possession_team"]["name"]
        first = next((e for e in evs if team(e) == attacking and e["type"]["name"] in ("Pass", "Shot")), None)
        if first and (name(first, "pass", "type") == "Corner" or name(first, "shot", "type") == "Corner"):
            found.add(possession)
    return found


# --- through ball (needs 360 freeze frames) ---------------------------------

def through_ball(events, frames, min_forward=10, defenders_split=2):
    found = set()
    for e in events:
        if e["type"]["name"] != "Pass" or name(e, "pass", "type") in RESTART_PASSES - {"Free Kick"}:
            continue
        frame = frames.get(e["id"])
        if not frame:
            continue
        (sx, sy), (ex, ey) = e["location"], e["pass"]["end_location"][:2]
        defenders = [p["location"] for p in frame if not p["teammate"] and not p["keeper"]]
        if ex - sx < min_forward or not defenders:
            continue
        deepest = max(x for x, _ in defenders)
        if not sx < deepest < ex:
            continue
        # defenders the ball goes past, and which side of the ball's path each one is on
        sides = []
        for x, y in defenders:
            if sx < x < ex:
                path_y = sy + (ey - sy) * (x - sx) / (ex - sx)
                sides.append(y > path_y)
        if len(sides) >= defenders_split and any(sides) and not all(sides):
            found.add(e["id"])
    return found


NEEDS_FRAMES = {"through_ball"}

DETECTORS = {
    "counterpress": counterpress,
    "cross_sb": cross,
    "cutback_sb": cutback,
    "switch_sb": switch,
    "pass_shot_assist": shot_assist,
    "counterattack_sb": counterattack,
    "phase_from_corner": corner_possession,
    "through_ball": through_ball,
}
