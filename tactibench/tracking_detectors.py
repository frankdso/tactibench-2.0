"""Tier B rules on tracking data.

Every rule works in one team's frame: that team ("us") attacks towards x = 105,
its own goal is at x = 0, pitch is 105 x 68 metres, 5 frames a second.
A rule returns windows as (first_frame, last_frame) index pairs.
"""

import math

import numpy as np

from .tracking import HZ, LENGTH, WIDTH

MIDDLE = WIDTH / 2
HALFWAY = LENGTH / 2


def frames(seconds):
    """How many frames fit inside `seconds` (rounded down), so "within N s" never looks past N s."""
    return int(seconds * HZ + 1e-9)


def runs(mask, period, min_seconds=0):
    """Stretches where mask is true, never crossing a period change, lasting at least min_seconds
    from the first frame's time to the last frame's time."""
    out, start = [], None
    need = math.ceil(min_seconds * HZ - 1e-9) + 1
    for i, on in enumerate(mask):
        if on and start is not None and period[i] != period[start]:
            if i - start >= need:
                out.append((start, i - 1))
            start = i
        elif on and start is None:
            start = i
        elif not on and start is not None:
            if i - start >= need:
                out.append((start, i - 1))
            start = None
    if start is not None and len(mask) - start >= need:
        out.append((start, len(mask) - 1))
    return out


def merge(windows, v, gap_s=10):
    """Join windows less than gap_s apart so one passage of play counts once,
    but never across a period change or a stoppage."""
    out = []
    for a, b in sorted(windows):
        if out:
            last = out[-1][1]
            same_play = v.period[a] == v.period[last] and (v.holder[last:a + 1] != 0).all()
            if a - last <= gap_s * HZ and same_play:
                out[-1] = (out[-1][0], max(last, b))
                continue
        out.append((a, b))
    return out


def near(points, target, radius):
    """How many of the players in points are within radius of target, per frame."""
    d = np.linalg.norm(points - target[:, None, :], axis=2)
    return np.nansum(d <= radius, axis=1)


def visible(points):
    return np.sum(~np.isnan(points[:, :, 0]), axis=1)


def speed(points, period):
    """Per-frame speed of each player in m/s; NaN on the first frame and the first frame of a period."""
    v = np.full(points.shape[:2], np.nan)
    v[1:] = np.linalg.norm(np.diff(points, axis=0), axis=2) * HZ
    v[1:][period[1:] != period[:-1]] = np.nan
    return v


def losses(v):
    """Frames where we had the ball and the opponent now has it, in live play."""
    ours = v.holder == 1
    theirs = v.holder == -1
    return [i for i in range(1, len(ours)) if theirs[i] and ours[i - 1] and v.period[i] == v.period[i - 1]]


def steady(v, i, lag, holder):
    """Frames i..i+lag are in one period and `holder` has the ball throughout."""
    j = i + lag
    return j < len(v.t) and v.period[j] == v.period[i] and (v.holder[i:j + 1] == holder).all()


# --- pressing ----------------------------------------------------------------

def high_press(v, build_up_depth=35, players_in_half=5, press_radius=10, close_pressers=2, min_duration=2):
    mask = (
        (v.holder == -1)
        & (v.ball[:, 0] >= LENGTH - build_up_depth)
        & (np.nansum(v.outfield[:, :, 0] >= HALFWAY, axis=1) >= players_in_half)
        & (near(v.outfield, v.ball, press_radius) >= close_pressers)
    )
    return merge(runs(mask, v.period, min_duration), v)


def counterpress_swarm(v, swarm_window=3, swarm_radius=10, swarm_players=3):
    # only frames where the opponent still has the ball count; a swarm after we've won it back isn't a press
    count = np.where(v.holder == -1, near(v.outfield, v.ball, swarm_radius), 0)
    found = []
    for i in losses(v):
        end = min(i + frames(swarm_window), len(count) - 1)
        while v.period[end] != v.period[i]:
            end -= 1
        # stop at the first frame the opponent no longer has it, so a later, separate loss can't count
        kept = np.flatnonzero(v.holder[i:end + 1] != -1)
        if kept.size:
            end = i + kept[0] - 1
        if end >= i and count[i:end + 1].max() >= swarm_players:
            found.append((i, end))
    return merge(found, v)


def left_press_trap(v, build_up_depth=35, regain_window=8, press_distance=3, players_ahead_of_ball=3):
    # "the left" as the pressing team sees it (y grows to our left), matching the entry's sketch
    start = (v.holder == -1) & (v.ball[:, 0] >= LENGTH - build_up_depth) & (v.ball[:, 1] >= 2 * WIDTH / 3)
    pressing = near(v.outfield, v.ball, press_distance) >= 1
    ahead = np.nansum(v.outfield[:, :, 0] > v.ball[:, None, 0], axis=1)
    found, i = [], 0
    while i < len(start):
        if not start[i]:
            i += 1
            continue
        end = min(i + frames(regain_window), len(start) - 1)
        hit = None
        for j in range(i + 1, end + 1):
            if v.period[j] != v.period[i] or v.holder[j] == 0:
                break  # a stoppage or the end of the half ends the attempt
            if v.holder[j] == 1:
                # pressing has to happen before the regain, not at it
                if v.ball[j, 0] >= HALFWAY and ahead[j] >= players_ahead_of_ball and pressing[i:j].any():
                    hit = (i, j)
                break
        if hit:
            found.append(hit)
            i = hit[1] + 1
        else:
            i += 1
    return merge(found, v)


# --- defensive shape ---------------------------------------------------------

def low_block(v, max_block_height=40, players_in_block=9, max_block_length=30, min_duration=5):
    xs = v.outfield[:, :, 0]
    in_block = np.nansum(xs <= max_block_height, axis=1)
    # the block's length is measured over the deepest players_in_block, so a lone striker doesn't count
    deep = np.sort(np.where(np.isnan(xs), np.inf, xs), axis=1)[:, :players_in_block]
    deep = np.where(np.isinf(deep), np.nan, deep)
    length = np.nanmax(deep, axis=1) - np.nanmin(deep, axis=1)
    mask = (v.holder == -1) & (v.ball[:, 0] <= HALFWAY) & (in_block >= players_in_block) & (length <= max_block_length)
    return merge(runs(mask, v.period, min_duration), v)


def high_line(v, min_line_height=40, min_duration=3, min_visible=8):
    deepest = np.nanmin(v.outfield[:, :, 0], axis=1)
    mask = ((v.holder == -1) & (v.ball[:, 0] >= HALFWAY) & (deepest >= min_line_height)
            & (visible(v.outfield) >= min_visible))
    return merge(runs(mask, v.period, min_duration), v)


# --- attacking ---------------------------------------------------------------

def wide_overload(v, wide_channel=20, overload_radius=15, overload_margin=2, min_duration=1):
    ours = near(v.outfield, v.ball, overload_radius)
    theirs = near(v.opp_outfield, v.ball, overload_radius)
    mask = (
        (v.holder == 1)
        & (v.ball[:, 0] >= HALFWAY)
        & (np.abs(v.ball[:, 1] - MIDDLE) >= wide_channel)
        & (ours - theirs >= overload_margin)
    )
    return merge(runs(mask, v.period, min_duration), v)


def offside_line(v):
    """Second-deepest opponent (keeper included), from our attacking side. NaN with fewer than two in view."""
    xs = np.where(np.isnan(v.opp[:, :, 0]), -np.inf, v.opp[:, :, 0])
    line = np.sort(xs, axis=1)[:, -2]
    return np.where(np.isinf(line), np.nan, line)


def run_in_behind(v, run_time=2, beyond_margin=2, min_speed=6):
    # onside at the start, and within run_time at least beyond_margin past the line, at speed
    line = offside_line(v)
    xs = v.outfield[:, :, 0]
    fast = speed(v.outfield, v.period) >= min_speed
    lag = frames(run_time)
    found = []
    for i in range(len(xs) - lag):
        if v.ball[i, 0] < HALFWAY - 10 or not steady(v, i, lag, 1):
            continue
        onside_then = xs[i] <= line[i]
        if not onside_then.any():
            continue
        for j in range(i + 1, i + lag + 1):
            beyond = xs[j] >= line[j] + beyond_margin
            if np.any(onside_then & beyond & np.any(fast[i + 1:j + 1], axis=0)):
                found.append((i, j))
                break
    return merge(found, v)


def round_the_carrier(v, carrier_wide, overlap_time, min_speed, overlap_margin, inside):
    """A teammate starts behind a wide ball carrier and, within overlap_time, gets ahead of them,
    either wider (outside) or between the ball and the middle of the pitch (inside)."""
    xs, ys = v.outfield[:, :, 0], v.outfield[:, :, 1]
    bx, by = v.ball[:, 0], v.ball[:, 1]
    fast = speed(v.outfield, v.period) >= min_speed
    has_ball = v.holder == 1
    lag = frames(overlap_time)
    found = []
    for i in range(len(xs) - lag):
        if not has_ball[i] or bx[i] < HALFWAY or abs(by[i] - MIDDLE) < carrier_wide:
            continue
        side = np.sign(by[i] - MIDDLE)
        started_behind = xs[i] < bx[i] - overlap_margin
        for j in range(i + 1, i + lag + 1):
            if v.period[j] != v.period[i] or not has_ball[j]:
                break
            ahead = xs[j] > bx[j] + overlap_margin
            runner_out = (ys[j] - MIDDLE) * side
            ball_out = (by[j] - MIDDLE) * side
            if inside:
                beside = (runner_out < ball_out - 1) & (runner_out > 0)
            else:
                beside = runner_out > ball_out + 1
            if np.any(started_behind & ahead & beside & np.any(fast[i + 1:j + 1], axis=0)):
                found.append((i, j))
                break
    return merge(found, v)


def overlapping_run(v, carrier_wide=15, overlap_time=4, min_speed=4, overlap_margin=2):
    return round_the_carrier(v, carrier_wide, overlap_time, min_speed, overlap_margin, inside=False)


def underlap(v, carrier_wide=15, overlap_time=4, min_speed=4, overlap_margin=2):
    return round_the_carrier(v, carrier_wide, overlap_time, min_speed, overlap_margin, inside=True)


def check_to_ball(v, front_players=3, drop_distance=5, drop_time=2, min_speed=3, ball_gap=10):
    # one of our three most advanced outfielders, well ahead of the ball, comes back towards it
    xs = v.outfield[:, :, 0]
    fast = speed(v.outfield, v.period) >= min_speed
    lag = frames(drop_time)
    found = []
    for i in range(len(xs) - lag):
        if not steady(v, i, lag, 1):
            continue
        order = np.argsort(np.where(np.isnan(xs[i]), -np.inf, xs[i]))[::-1][:front_players]
        for k in order:
            if xs[i, k] - v.ball[i, 0] < ball_gap:
                continue
            later = xs[i + 1:i + lag + 1, k]
            if np.all(np.isnan(later)):
                continue
            j = i + 1 + int(np.nanargmin(later))
            if xs[i, k] - xs[j, k] >= drop_distance and fast[i + 1:j + 1, k].any():
                found.append((i, j))
                break
    return merge(found, v)


def false_nine_drop(v, drop_distance=10, drop_time=4, max_end_x=70):
    # our most advanced outfielder drops from beyond max_end_x to at or behind it, within drop_time
    xs = v.outfield[:, :, 0]
    lag = frames(drop_time)
    found = []
    for i in range(len(xs) - lag):
        if not steady(v, i, lag, 1) or np.all(np.isnan(xs[i])):
            continue
        k = np.nanargmax(xs[i])
        later = xs[i + 1:i + lag + 1, k]
        if xs[i, k] <= max_end_x or np.all(np.isnan(later)):
            continue
        j = i + 1 + int(np.nanargmin(later))
        if xs[j, k] <= max_end_x and xs[i, k] - xs[j, k] >= drop_distance:
            found.append((i, j))
    return merge(found, v)


def diagonal_run(v, start_wide=15, run_time=3, min_forward=5, min_inward=8, min_speed=5):
    # a wide player runs forward and in towards the middle, without crossing to the other side
    xs, ys = v.outfield[:, :, 0], v.outfield[:, :, 1]
    fast = speed(v.outfield, v.period) >= min_speed
    lag = frames(run_time)
    found = []
    for i in range(len(xs) - lag):
        if v.ball[i, 0] < HALFWAY - 10 or not steady(v, i, lag, 1):
            continue
        out_then = ys[i] - MIDDLE
        wide = np.abs(out_then) >= start_wide
        if not wide.any():
            continue
        side = np.sign(out_then)
        for j in range(i + 1, i + lag + 1):
            out_now = (ys[j] - MIDDLE) * side
            # never on the far side of the middle at any frame of the run so far
            stayed = np.all((ys[i:j + 1] - MIDDLE) * side >= 0, axis=0)
            inward = (np.abs(out_then) - out_now >= min_inward) & stayed
            forward = xs[j] - xs[i] >= min_forward
            if np.any(wide & inward & forward & np.any(fast[i + 1:j + 1], axis=0)):
                found.append((i, j))
                break
    return merge(found, v)


def rest_defence(v, rest_margin=1, min_duration=3):
    ours_back = np.nansum(v.outfield[:, :, 0] < HALFWAY, axis=1)
    theirs_high = np.nansum(v.opp_outfield[:, :, 0] < HALFWAY, axis=1)
    mask = (v.holder == 1) & (v.ball[:, 0] >= HALFWAY) & (theirs_high >= 1) & (ours_back >= theirs_high + rest_margin)
    return merge(runs(mask, v.period, min_duration), v)


def offside_trap(v, step_time=1.5, step_distance=4, min_visible=8):
    # within step_time our deepest outfielder steps up step_distance, and an opponent who was level
    # with or behind him (nearer halfway) is left beyond him, in our half
    line = np.where(visible(v.outfield) >= min_visible, np.nanmin(v.outfield[:, :, 0], axis=1), np.nan)
    opp_x = v.opp_outfield[:, :, 0]
    lag = frames(step_time)
    found = []
    for i in range(len(line) - lag):
        if np.isnan(line[i]) or not steady(v, i, lag, -1):
            continue
        level = opp_x[i] >= line[i]
        if not level.any():
            continue
        for j in range(i + 1, i + lag + 1):
            if line[j] - line[i] < step_distance:
                continue
            caught = level & (opp_x[j] < line[j]) & (opp_x[j] < HALFWAY)
            if np.any(caught):
                found.append((i, j))
                break
    return merge(found, v)


# Each rule, and a looser version whose extra windows become the near-misses.
RULES = {
    "high_press": (high_press, {"players_in_half": 4, "close_pressers": 1}),
    "counterpress_swarm": (counterpress_swarm, {"swarm_players": 2}),
    "left_press_trap": (left_press_trap, {"regain_window": 12, "players_ahead_of_ball": 2}),
    "low_block": (low_block, {"max_block_height": 45, "max_block_length": 35}),
    "high_line": (high_line, {"min_line_height": 35}),
    "wide_overload": (wide_overload, {"overload_margin": 1}),
    "run_in_behind": (run_in_behind, {"min_speed": 5, "beyond_margin": 1}),
    "overlapping_run": (overlapping_run, {"min_speed": 3, "carrier_wide": 12}),
    "underlap": (underlap, {"min_speed": 3, "carrier_wide": 12}),
    "check_to_ball": (check_to_ball, {"drop_distance": 4, "min_speed": 2}),
    "false_nine_drop": (false_nine_drop, {"drop_distance": 7}),
    "diagonal_run": (diagonal_run, {"min_inward": 6, "min_speed": 4}),
    "rest_defence": (rest_defence, {"rest_margin": 0}),
    "offside_trap": (offside_trap, {"step_distance": 3}),
}
