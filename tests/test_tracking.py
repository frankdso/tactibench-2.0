from types import SimpleNamespace

import numpy as np

from tactibench.tracking import HZ
from tactibench.tracking_detectors import counterpress_swarm, high_line, merge, run_in_behind, runs
from tactibench.verify import kappa


def scene(frames, us, opp, ball, holder):
    """A fake View: us/opp are (frames, players, 2) arrays, keeper not included in us."""
    return SimpleNamespace(
        t=np.arange(frames) / HZ, period=np.ones(frames, int),
        us=us, outfield=us, opp=opp, opp_outfield=opp,
        ball=ball, holder=np.asarray(holder),
    )


def test_runs_stop_at_period_change():
    mask = np.array([1, 1, 1, 1, 0, 1, 1], bool)
    period = np.array([1, 1, 2, 2, 2, 2, 2])
    assert runs(mask, period) == [(0, 1), (2, 3), (5, 6)]


def test_merge_joins_close_windows():
    assert merge([(0, 5), (20, 30), (200, 210)], gap_s=10) == [(0, 30), (200, 210)]


def test_high_line_needs_the_deepest_player_high():
    n = 5 * HZ
    us = np.tile([[45.0, 20.0], [50.0, 40.0]], (n, 1, 1))
    opp = np.tile([[80.0, 30.0]], (n, 1, 1))
    ball = np.tile([75.0, 30.0], (n, 1))
    assert high_line(scene(n, us, opp, ball, [-1] * n)) == [(0, n - 1)]
    us[:, 0, 0] = 30.0
    assert high_line(scene(n, us, opp, ball, [-1] * n)) == []


def test_counterpress_swarm_counts_players_near_the_ball():
    n = 4 * HZ
    ball = np.tile([60.0, 34.0], (n, 1))
    us = np.tile([[58.0, 34.0], [62.0, 30.0], [61.0, 38.0], [20.0, 10.0]], (n, 1, 1))
    opp = np.tile([[60.0, 35.0]], (n, 1, 1))
    holder = [1] * HZ + [-1] * (n - HZ)
    assert counterpress_swarm(scene(n, us, opp, ball, holder))
    us[:, 2] = [30.0, 60.0]
    assert not counterpress_swarm(scene(n, us, opp, ball, holder))


def test_run_in_behind_needs_the_runner_to_get_past_the_line():
    n = 3 * HZ
    line = np.tile([[80.0, 30.0], [80.0, 40.0], [100.0, 34.0]], (n, 1, 1))
    runner = np.zeros((n, 1, 2))
    runner[:, 0, 0] = np.linspace(79.0, 79.0 + 1.6 * (n - 1), n)  # 8 m/s
    runner[:, 0, 1] = 35.0
    ball = np.tile([60.0, 34.0], (n, 1))
    assert run_in_behind(scene(n, runner, line, ball, [1] * n))
    runner[:, 0, 0] = 79.0
    assert not run_in_behind(scene(n, runner, line, ball, [1] * n))


def test_kappa():
    assert kappa(["yes", "no", "yes", "no"], ["yes", "no", "yes", "no"]) == 1.0
    assert kappa(["yes", "yes", "no", "no"], ["yes", "no", "yes", "no"]) == 0.0
