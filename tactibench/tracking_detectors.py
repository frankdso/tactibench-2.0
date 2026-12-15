"""Tier B rules on tracking data.

Every rule works in one team's frame: that team ("us") attacks towards x = 105,
its own goal is at x = 0, pitch is 105 x 68 metres, 5 frames a second.
A rule returns windows as (first_frame, last_frame) index pairs.
"""

import numpy as np

from .tracking import HZ, LENGTH, WIDTH

MIDDLE = WIDTH / 2
HALFWAY = LENGTH / 2


def runs(mask, period, min_frames=1):
    """Contiguous stretches where mask is true, never crossing a period change."""
    out, start = [], None
    for i, on in enumerate(mask):
        if on and start is not None and period[i] != period[start]:
            if i - start >= min_frames:
                out.append((start, i - 1))
            start = i
        elif on and start is None:
            start = i
        elif not on and start is not None:
            if i - start >= min_frames:
                out.append((start, i - 1))
            start = None
    if start is not None and len(mask) - start >= min_frames:
        out.append((start, len(mask) - 1))
    return out


def merge(windows, gap_s=10):
    """Join windows less than gap_s apart so one passage of play counts once."""
    out = []
    for a, b in sorted(windows):
        if out and a - out[-1][1] <= gap_s * HZ:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def near(points, target, radius):
    """How many of the players in points are within radius of target, per frame."""
    d = np.linalg.norm(points - target[:, None, :], axis=2)
    return np.nansum(d <= radius, axis=1)


def speed(points):
    """Per-frame speed of each player in m/s (NaN where unknown)."""
    v = np.full(points.shape[:2], np.nan)
    v[1:] = np.linalg.norm(np.diff(points, axis=0), axis=2) * HZ
    return v


def losses(v):
    """Frames where we had the ball and the opponent now has it, in live play."""
    ours = v.holder == 1
    theirs = v.holder == -1
    return [i for i in range(1, len(ours)) if theirs[i] and ours[i - 1] and v.period[i] == v.period[i - 1]]


# --- pressing ----------------------------------------------------------------

def high_press(v, build_up_depth=35, players_in_half=5, press_radius=10, close_pressers=2, min_duration=2):
    mask = (
        (v.holder == -1)
        & (v.ball[:, 0] >= LENGTH - build_up_depth)
        & (np.nansum(v.outfield[:, :, 0] >= HALFWAY, axis=1) >= players_in_half)
        & (near(v.outfield, v.ball, press_radius) >= close_pressers)
    )
    return merge(runs(mask, v.period, int(min_duration * HZ)))


def counterpress_swarm(v, swarm_window=3, swarm_radius=10, swarm_players=3):
    count = near(v.outfield, v.ball, swarm_radius)
    found = []
    for i in losses(v):
        end = min(i + int(swarm_window * HZ), len(count) - 1)
        if v.period[end] == v.period[i] and count[i:end + 1].max() >= swarm_players:
            found.append((max(i - HZ, 0), end))
    return merge(found)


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
        end = min(i + int(regain_window * HZ), len(start) - 1)
        for j in range(i + 1, end + 1):
            if v.period[j] != v.period[i]:
                break
            if v.holder[j] == 1:
                if v.ball[j, 0] >= HALFWAY and ahead[j] >= players_ahead_of_ball and pressing[i:j + 1].any():
                    found.append((i, j))
                break
        i = end + 1 if found and found[-1][0] == i else i + 1
    return merge(found)


# --- defensive shape ---------------------------------------------------------

def low_block(v, max_block_height=40, players_in_block=9, max_block_length=30, min_duration=5):
    xs = v.outfield[:, :, 0]
    in_block = np.nansum(xs <= max_block_height, axis=1)
    length = np.nanmax(xs, axis=1) - np.nanmin(xs, axis=1)
    mask = (v.holder == -1) & (v.ball[:, 0] <= HALFWAY) & (in_block >= players_in_block) & (length <= max_block_length + 10)
    # the block's length is measured over the deepest players_in_block, so a lone striker doesn't count
    deep = np.sort(np.where(np.isnan(xs), np.inf, xs), axis=1)[:, :players_in_block]
    deep_length = np.where(np.isinf(deep), np.nan, deep)
    mask &= (np.nanmax(deep_length, axis=1) - np.nanmin(deep_length, axis=1)) <= max_block_length
    return merge(runs(mask, v.period, int(min_duration * HZ)))


def high_line(v, min_line_height=40, min_duration=3):
    deepest = np.nanmin(v.outfield[:, :, 0], axis=1)
    mask = (v.holder == -1) & (v.ball[:, 0] >= HALFWAY) & (deepest >= min_line_height)
    return merge(runs(mask, v.period, int(min_duration * HZ)))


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
    return merge(runs(mask, v.period, int(min_duration * HZ)))


def offside_line(v):
    """Second-deepest opponent (keeper included), from our attacking side."""
    xs = np.where(np.isnan(v.opp[:, :, 0]), -np.inf, v.opp[:, :, 0])
    return np.sort(xs, axis=1)[:, -2]


def run_in_behind(v, run_time=2, beyond_margin=2, min_speed=6):
    line = offside_line(v)
    xs = v.outfield[:, :, 0]
    fast = speed(v.outfield) >= min_speed
    has_ball = (v.holder == 1)
    lag = int(run_time * HZ)
    found = []
    for i in range(len(xs) - lag):
        if not has_ball[i] or v.ball[i, 0] < HALFWAY - 10:
            continue
        j = i + lag
        if v.period[j] != v.period[i] or not has_ball[i:j + 1].all():
            continue
        onside_then = xs[i] <= line[i]
        beyond_now = xs[j] >= line[j] + beyond_margin
        if np.any(onside_then & beyond_now & np.any(fast[i:j + 1], axis=0)):
            found.append((i, j))
    return merge(found)


def overlapping_run(v, carrier_wide=15, overlap_time=4, min_speed=4, overlap_margin=2):
    xs, ys = v.outfield[:, :, 0], v.outfield[:, :, 1]
    bx, by = v.ball[:, 0], v.ball[:, 1]
    fast = speed(v.outfield) >= min_speed
    has_ball = v.holder == 1
    lag = int(overlap_time * HZ)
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
            outside = (ys[j] - MIDDLE) * side > (by[j] - MIDDLE) * side + 1
            if np.any(started_behind & ahead & outside & np.any(fast[i:j + 1], axis=0)):
                found.append((i, j))
                break
    return merge(found)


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
}
