"""Tier C: run rival definitions of the same pattern on the same matches and see how much they agree.

Nothing here is scored against a flag. StatsBomb's own definitions are read straight from its labels,
because for this comparison the label *is* StatsBomb's definition.
"""

import json
from datetime import datetime, timezone
from math import hypot

from .corpus import CORPUS, ROOT
from .detectors import RESTART_PASSES, by_possession, gains_control, is_restart, team
from .flags import FLAGS
from .splits import match_ids
from .statsbomb import clock, events, freeze_frames, name

OUT = ROOT / "results" / "contested"
EVALUATOR = "tactibench/contested.py (handwritten reading of the provider definition on StatsBomb events, not a PitchQL compiler)"
SET_PIECES = {"Corner", "Free Kick", "Goal Kick", "Kick Off", "Throw-in"}


def metres(x, y):
    return x * 105 / 120, y * 68 / 80


def to_goal(x, y):
    mx, my = metres(x, y)
    return hypot(105 - mx, 34 - my)


def in_penalty_area(x, y):
    return x >= 102 and 18 <= y <= 62


def passes(evs):
    return [e for e in evs if e["type"]["name"] == "Pass"]


def completed(e):
    return name(e, "pass", "outcome") is None


# --- progressive passes -------------------------------------------------------

def progressive_opta(evs, min_start_x=40, min_progress=0.25):
    found = set()
    for e in passes(evs):
        if name(e, "pass", "type") == "Throw-in":
            continue  # Opta keeps throw-ins apart from passes
        start, end = e["location"], e["pass"]["end_location"]
        if completed(e) and start[0] >= min_start_x and to_goal(*end) <= (1 - min_progress) * to_goal(*start):
            found.add(e["id"])
    return found


def progressive_wyscout(evs, own_half_gain=30, cross_half_gain=15, opp_half_gain=10):
    # Wyscout measures to the next touch; the pass end location stands in for it here
    found = set()
    for e in passes(evs):
        start, end = e["location"], e["pass"]["end_location"]
        gain = to_goal(*start) - to_goal(*end)
        if end[0] <= start[0]:
            continue  # Wyscout counts passes towards the opponent's goal only
        start_own, end_own = start[0] < 60, end[0] < 60
        if start_own and end_own:
            needed = own_half_gain
        elif start_own != end_own:
            needed = cross_half_gain
        else:
            needed = opp_half_gain
        if gain >= needed:
            found.add(e["id"])
    return found


# --- crosses ------------------------------------------------------------------

def cross_wyscout(evs, flank_width=23):
    flank = flank_width * 80 / 68
    found = set()
    for e in passes(evs):
        if name(e, "pass", "type") in SET_PIECES:
            continue
        (sx, sy), end = e["location"], e["pass"]["end_location"]
        if sx >= 60 and (sy <= flank or sy >= 80 - flank) and in_penalty_area(*end[:2]):
            found.add(e["id"])
    return found


def cross_event_based(evs):
    # the wide attacking area from the entry's sketch: last third, outer 21% of the width
    found = set()
    for e in passes(evs):
        if name(e, "pass", "type") in SET_PIECES:
            continue
        (sx, sy), end = e["location"], e["pass"]["end_location"]
        if sx >= 80.4 and (sy <= 16.8 or sy >= 63.2) and in_penalty_area(*end[:2]):
            found.add(e["id"])
    return found


# --- cutback ------------------------------------------------------------------

def cutback_opta(evs, byline_x=114):
    # "not a cross" uses StatsBomb's cross label, since Opta's own cross has no thresholds to rebuild it from
    found = set()
    for e in passes(evs):
        (sx, sy), end = e["location"], e["pass"]["end_location"]
        if in_penalty_area(sx, sy) and sx >= byline_x and end[0] < sx and not e["pass"].get("cross"):
            found.add(e["id"])
    return found


# --- through balls (360 subset only) ------------------------------------------

def with_frames(evs, frames, min_visible=8):
    # 360 frames only show what the camera saw; with fewer than 8 outfield defenders in view the
    # deepest visible one is often a midfielder, not the back line
    for e in passes(evs):
        if name(e, "pass", "type") in RESTART_PASSES - {"Free Kick"}:
            continue
        frame = frames.get(e["id"])
        defenders = [p["location"] for p in frame or [] if not p["teammate"] and not p["keeper"]]
        if len(defenders) >= min_visible:
            yield e, defenders


def through_ball_opta(evs, frames, min_forward=10):
    # "splits the defence": defenders on both sides of the ball's path, between where it starts and ends
    found = set()
    for e, defenders in with_frames(evs, frames):
        (sx, sy), (ex, ey) = e["location"], e["pass"]["end_location"][:2]
        if ex - sx < min_forward:
            continue
        sides = {y > sy + (ey - sy) * (x - sx) / (ex - sx) for x, y in defenders if sx < x < ex}
        if sides == {True, False}:
            found.add(e["id"])
    return found


def through_pass_wyscout(evs, frames):
    # "into the space behind the defensive line": the deepest visible outfield defender
    found = set()
    for e, defenders in with_frames(evs, frames):
        sx, ex = e["location"][0], e["pass"]["end_location"][0]
        deepest = max(x for x, _ in defenders)
        if sx < deepest < ex:
            found.add(e["id"])
    return found


def through_ball_flag(evs, frames):
    usable = {e["id"] for e, _ in with_frames(evs, frames)}
    return FLAGS["through_ball"](evs) & usable


# --- possessions --------------------------------------------------------------

ON_BALL = {"Pass", "Carry", "Dribble", "Shot", "Ball Receipt*", "Ball Recovery", "Interception", "Clearance",
           "Goal Keeper", "Duel", "50/50", "Miscontrol", "Dispossessed", "Shield"}


def possession_starts(evs):
    """(possession, first controlled action of the team in possession, its on-ball events) for open-play regains.

    A regain needs the other team to have had the previous possession in the same period, no restart
    before the first controlled action, and a controlled action at all (a lost duel or a clearance isn't one).
    """
    previous = None
    for possession, group in sorted(by_possession(evs).items()):
        attacking = group[0]["possession_team"]["name"]
        period = group[0]["period"]
        own = [e for e in group if team(e) == attacking and e["type"]["name"] in ON_BALL and "location" in e]
        before, previous = previous, (attacking, period)
        if not own or before is None or before != (before[0], period) or before[0] == attacking:
            continue
        first = next((e for e in own if gains_control(e)), None)
        if first is None or any(is_restart(e) for e in own[:own.index(first) + 1]):
            continue
        yield possession, first, own[own.index(first):]


def high_turnover_opta(evs, max_distance_from_goal=40, goal_line=False):
    found = set()
    for possession, first, _ in possession_starts(evs):
        mx, _ = metres(*first["location"][:2])
        distance = 105 - mx if goal_line else to_goal(*first["location"][:2])
        if distance <= max_distance_from_goal:
            found.add(possession)
    return found


def high_recovery_wyscout(evs, high_third_x=80):
    return {p for p, first, _ in possession_starts(evs) if first["location"][0] >= high_third_x}


def ball_recovery_wyscout(evs):
    return {p for p, _, _ in possession_starts(evs)}


def ball_recovery_opta(evs):
    return {p for p, first, _ in possession_starts(evs)
            if first["type"]["name"] == "Ball Recovery" and gains_control(first)}


def counterattack_fifa(evs, max_time_to_final_third=10, max_passes=4, attacking_third_x=80):
    found = set()
    for possession, first, own in possession_starts(evs):
        if first["location"][0] >= attacking_third_x:
            continue
        start = clock(first)
        passes_made = 0
        for e in own:
            if e["period"] != first["period"] or clock(e) - start > max_time_to_final_third:
                break
            kind = e["type"]["name"]
            end = None
            if kind == "Pass" and completed(e):
                end = e["pass"]["end_location"]
            elif kind == "Carry":
                end = e["carry"]["end_location"]
            # the ball has to get there under control and in time: a completed pass or carry that arrives
            # within the limit (start time plus StatsBomb's duration), or a controlled touch already in the third
            arrives = clock(e) + (e.get("duration") or 0) - start <= max_time_to_final_third
            reached = ((gains_control(e) and e["location"][0] >= attacking_third_x)
                       or bool(end and end[0] >= attacking_third_x and arrives))
            if kind == "Pass":
                passes_made += 1
            if reached:
                if passes_made <= max_passes:
                    found.add(possession)
                break
    return found


# --- counterpressing, counted per turnover ------------------------------------

def turnovers(evs):
    """Each open-play loss: (team that lost it, period, time, seconds until it had the ball back or None)."""
    gains = [(team(e), e["period"], clock(e), is_restart(e)) for e in evs if gains_control(e)]
    out = []
    for i in range(1, len(gains)):
        loser, winner = gains[i - 1][0], gains[i][0]
        _, period, t, restart = gains[i]
        if loser == winner or restart or gains[i - 1][1] != period:
            continue
        back = None
        for who, p, later, again_restart in gains[i + 1:]:
            if p != period:
                break
            if who == loser:
                back = None if again_restart else later - t
                break
        out.append((loser, period, round(t, 2), back))
    return out


def counterpress_recovery_wyscout(evs, max_opponent_possession=5):
    return {(who, p, t) for who, p, t, back in turnovers(evs) if back is not None and back < max_opponent_possession}


def counterpress_flag(evs, window=5):
    """Turnovers with a StatsBomb counterpress action. Each action belongs to the latest turnover before it."""
    lost = sorted(((who, p, t) for who, p, t, _ in turnovers(evs)), key=lambda k: (k[1], k[2]))
    found = set()
    for e in evs:
        if not e.get("counterpress"):
            continue
        who, p, s = team(e), e["period"], clock(e)
        before = [k for k in lost if k[0] == who and k[1] == p and k[2] <= s]
        if before and s - before[-1][2] <= window:
            found.add(before[-1])
    return found


# --- the comparisons ------------------------------------------------------------

def all_passes(evs, frames):
    return {e["id"] for e in passes(evs)}


def framed_passes(evs, frames):
    return {e["id"] for e, _ in with_frames(evs, frames)}


def starts(evs, frames):
    return {p for p, _, _ in possession_starts(evs)}


def all_possessions(evs, frames):
    return set(by_possession(evs))


def all_turnovers(evs, frames):
    return {(who, p, t) for who, p, t, _ in turnovers(evs)}


def flag(pattern):
    return lambda evs: FLAGS[pattern](evs)


# group -> (what is counted, every item that could be counted, the rival readings)
GROUPS = {
    "progressive_pass": ("passes", all_passes, {
        "progressive_pass_opta": progressive_opta,
        "progressive_pass_wyscout": progressive_wyscout,
    }),
    "cross": ("passes", all_passes, {
        "cross_sb": flag("cross_sb"),
        "cross_wyscout": cross_wyscout,
        "cross_event_based": cross_event_based,
    }),
    "cutback": ("passes", all_passes, {
        "cutback_sb": flag("cutback_sb"),
        "cutback_opta": cutback_opta,
    }),
    "through_ball": ("passes other than corners, goal kicks, kick-offs and throw-ins (free kicks stay in), with a 360 frame showing 8+ outfield defenders", framed_passes, {
        "through_ball": through_ball_flag,
        "through_ball_opta": through_ball_opta,
        "through_pass_wyscout": through_pass_wyscout,
    }),
    "high_regain": ("open-play possession starts", starts, {
        "high_turnover_opta": high_turnover_opta,
        "high_turnover_opta (goal-line reading)": lambda evs: high_turnover_opta(evs, goal_line=True),
        "high_recovery_wyscout": high_recovery_wyscout,
    }),
    "recovery": ("open-play possession starts", starts, {
        "ball_recovery_opta": ball_recovery_opta,
        "ball_recovery_wyscout": ball_recovery_wyscout,
    }),
    "counterattack": ("possessions", all_possessions, {
        "counterattack_sb": flag("counterattack_sb"),
        "counterattack_fifa": counterattack_fifa,
    }),
    "counterpress": ("open-play turnovers", all_turnovers, {
        "counterpress": counterpress_flag,
        "counterpress_recovery_wyscout": counterpress_recovery_wyscout,
    }),
}

NEEDS_FRAMES = {through_ball_flag, through_ball_opta, through_pass_wyscout}

# entries whose own query is what runs here (the StatsBomb ones keep their Tier A rule as their query)
RUNS_QUERY = {"progressive_pass_opta", "progressive_pass_wyscout", "cross_wyscout", "cross_event_based",
              "cutback_opta", "through_ball_opta", "through_pass_wyscout", "high_turnover_opta",
              "high_recovery_wyscout", "ball_recovery_opta", "ball_recovery_wyscout", "counterattack_fifa",
              "counterpress_recovery_wyscout"}


def kappa(a, b, pool):
    """Cohen's kappa over the pool. When one reading takes the whole pool it is 0 by definition (agreement
    equals chance), which says nothing about the other reading; None only when chance agreement is total."""
    n = len(pool)
    if not n:
        return None
    agree = (len(a & b) + n - len(a | b)) / n
    pa, pb = len(a) / n, len(b) / n
    chance = pa * pb + (1 - pa) * (1 - pb)
    return round((agree - chance) / (1 - chance), 3) if chance < 1 else None


def overlap(a, b, pool):
    both = len(a & b)
    union = len(a | b)
    return {"both": both, "jaccard": round(both / union, 3) if union else None,
            "kappa": kappa(a, b, pool),
            "share_of_first": round(both / len(a), 3) if a else None,
            "share_of_second": round(both / len(b), 3) if b else None}


def compare(split="dev"):
    ids = match_ids(split)
    found = {g: {n: set() for n in rules} for g, (_, _, rules) in GROUPS.items()}
    pools = {g: set() for g in GROUPS}
    for match_id in ids:
        evs = events(match_id)
        frames = freeze_frames(match_id)
        for group, (_, pool, rules) in GROUPS.items():
            pools[group] |= {(match_id, k) for k in pool(evs, frames)}
            for rule_name, rule in rules.items():
                keys = rule(evs, frames) if rule in NEEDS_FRAMES else rule(evs)
                found[group][rule_name] |= {(match_id, k) for k in keys}

    report = {"split": split, "matches": len(ids), "groups": {}}
    for group, (unit, _, rules) in GROUPS.items():
        names = list(rules)
        pool = pools[group]
        stray = {n: len(found[group][n] - pool) for n in names if found[group][n] - pool}
        assert not stray, f"{group}: readings counted items outside the pool {stray}"
        pairs = []
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                pairs.append({"first": a, "second": b, **overlap(found[group][a], found[group][b], pool)})
        report["groups"][group] = {"unit": unit, "pool": len(pool),
                                   "counts": {n: len(found[group][n]) for n in names}, "pairs": pairs}
    return report


def save(report):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{report['split']}.json"
    report = {**report, "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    path.write_text(json.dumps(report, indent=2) + "\n")
    return path


def record(report, path):
    """Write each pair's overlap into both entries."""
    rows = {}
    for group in report["groups"].values():
        for pair in group["pairs"]:
            for me, other in ((pair["first"], pair["second"]), (pair["second"], pair["first"])):
                rows.setdefault(me, []).append({
                    "other": other,
                    "split": report["split"],
                    "matches": report["matches"],
                    "unit": group["unit"],
                    "count": group["counts"][me],
                    "other_count": group["counts"][other],
                    "pool": group["pool"],
                    "both": pair["both"],
                    "jaccard": pair["jaccard"],
                    "kappa": pair["kappa"],
                    "results_file": str(path.relative_to(ROOT)),
                })

    for pid, overlaps in rows.items():
        entry_path = CORPUS / "entries" / f"{pid}.json"
        if not entry_path.exists():
            continue  # a reading that isn't an entry of its own, like Opta's goal-line variant
        entry = json.loads(entry_path.read_text())
        entry["evidence"]["overlaps"] = overlaps
        if pid in RUNS_QUERY:
            entry["query"]["status"] = "executed"
            entry["query"]["evaluator"] = EVALUATOR
        entry_path.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
