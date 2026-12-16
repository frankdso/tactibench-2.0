import numpy as np

from tactibench.event_rules import press_backpass, short_corner, third_man, wall_pass
from tactibench.tracking import HZ
from tactibench.tracking_detectors import offside_trap, overlapping_run, rest_defence, underlap
from test_tracking import scene


def a_pass(pid, who, to, start, end, t, possession=1, kind=None, length=10):
    p = {"end_location": end, "recipient": {"id": to}, "length": length}
    if kind:
        p["type"] = {"name": kind}
    return {"id": pid, "type": {"name": "Pass"}, "player": {"id": who}, "team": {"name": "A"},
            "location": start, "pass": p, "possession": possession, "period": 1, "timestamp": t}


def test_wall_pass_and_third_man_are_told_apart():
    one_two = [a_pass("p1", 1, 2, [60, 40], [70, 30], "00:00:01.000"),
               a_pass("p2", 2, 1, [70, 30], [75, 42], "00:00:02.000")]
    assert wall_pass(one_two) == {"p1"}
    assert third_man(one_two) == set()

    layoff = [a_pass("p1", 1, 2, [60, 40], [70, 40], "00:00:01.000"),
              a_pass("p2", 2, 3, [70, 40], [80, 20], "00:00:02.000")]
    assert third_man(layoff) == {"p1"}
    assert wall_pass(layoff) == set()


def test_third_man_needs_a_quick_layoff():
    slow = [a_pass("p1", 1, 2, [60, 40], [70, 40], "00:00:01.000"),
            a_pass("p2", 2, 3, [70, 40], [80, 20], "00:00:05.000")]
    assert third_man(slow) == set()


def test_third_man_layoff_must_be_first_time():
    carry = {"id": "c1", "type": {"name": "Carry"}, "player": {"id": 2}, "team": {"name": "A"}, "period": 1,
             "location": [70, 40], "carry": {"end_location": [74, 40]}, "possession": 1, "timestamp": "00:00:01.500"}
    layoff = [a_pass("p1", 1, 2, [60, 40], [70, 40], "00:00:01.000"), carry,
              a_pass("p2", 2, 3, [74, 40], [85, 20], "00:00:02.000")]
    assert third_man(layoff) == set()


def test_back_pass_press_must_be_on_the_receiver():
    back = a_pass("p1", 1, 2, [50, 40], [30, 40], "00:00:01.000")
    receipt = {"id": "r1", "type": {"name": "Ball Receipt*"}, "player": {"id": 2}, "team": {"name": "A"},
               "location": [30, 40], "period": 1, "possession": 1, "timestamp": "00:00:02.000"}

    def pressure(on):
        return {"id": "x1", "type": {"name": "Pressure"}, "player": {"id": 9}, "team": {"name": "B"},
                "location": [89, 40], "period": 1, "possession": 1, "timestamp": "00:00:02.500",
                "related_events": [on]}
    assert press_backpass([back, receipt, pressure("r1")]) == {"p1"}
    assert press_backpass([back, receipt, pressure("p1")]) == set()  # pressing the passer, not the receiver


def test_short_corner_by_length():
    evs = [a_pass("short", 1, 2, [120, 0], [110, 5], "00:00:01.000", kind="Corner", length=11),
           a_pass("long", 1, 2, [120, 0], [110, 40], "00:00:30.000", kind="Corner", length=42)]
    assert short_corner(evs) == {"short"}


def wide_carrier(runner_y):
    """Ball held wide on our left at y = 60; one teammate runs from behind to ahead of it at runner_y."""
    n = 5 * HZ
    ball = np.tile([70.0, 60.0], (n, 1))
    runner = np.zeros((n, 1, 2))
    runner[:, 0, 0] = np.linspace(64.0, 64.0 + 1.2 * (n - 1), n)  # 6 m/s
    runner[:, 0, 1] = runner_y
    opp = np.tile([[90.0, 40.0]], (n, 1, 1))
    return scene(n, runner, opp, ball, [1] * n)


def test_underlap_goes_inside_and_overlap_outside():
    inside, outside = wide_carrier(52.0), wide_carrier(65.0)
    assert underlap(inside) and not overlapping_run(inside)
    assert overlapping_run(outside) and not underlap(outside)


def test_rest_defence_needs_a_spare_defender():
    n = 4 * HZ
    ball = np.tile([80.0, 34.0], (n, 1))
    us = np.tile([[40.0, 25.0], [40.0, 45.0], [85.0, 30.0]], (n, 1, 1))
    opp = np.tile([[45.0, 34.0], [90.0, 34.0]], (n, 1, 1))
    assert rest_defence(scene(n, us, opp, ball, [1] * n))
    opp[:, 1] = [45.0, 50.0]  # a second forward stays up: two against two
    assert not rest_defence(scene(n, us, opp, ball, [1] * n))


def test_offside_trap_catches_the_runner():
    n = 3 * HZ
    us = np.zeros((n, 2, 2))
    step = 7  # 6 m in 1.4 s, then hold
    us[:, :, 0] = np.concatenate([np.linspace(30.0, 36.0, step + 1), np.full(n - step - 1, 36.0)])[:, None]
    us[:, 0, 1], us[:, 1, 1] = 25.0, 45.0
    opp = np.tile([[31.0, 34.0], [60.0, 34.0]], (n, 1, 1))
    ball = np.tile([60.0, 34.0], (n, 1))
    assert offside_trap(scene(n, us, opp, ball, [-1] * n), min_visible=2)
    opp[:, 0, 0] = 40.0  # stays ahead of the line the whole time
    assert not offside_trap(scene(n, us, opp, ball, [-1] * n), min_visible=2)


def test_box_entry_counts_when_the_ball_arrives_not_when_it_starts():
    def ev(pid, team, possession, t, start, end, duration=0.5):
        return {"id": pid, "type": {"name": "Pass"}, "player": {"id": pid}, "team": {"name": team},
                "possession_team": {"name": team}, "possession": possession, "period": 1,
                "timestamp": t, "location": start, "duration": duration,
                "pass": {"end_location": end, "recipient": {"id": 9}}}
    from tactibench.event_rules import regain_box_entry
    theirs = ev("b1", "B", 1, "00:00:00.000", [60, 40], [70, 40])
    regain = ev("a1", "A", 2, "00:00:01.000", [40, 40], [50, 40])
    on_time = ev("a2", "A", 2, "00:00:09.000", [90, 40], [110, 40], duration=1.0)
    late = ev("a2", "A", 2, "00:00:09.000", [90, 40], [110, 40], duration=2.5)
    assert regain_box_entry([theirs, regain, on_time]) == {2}
    assert regain_box_entry([theirs, regain, late]) == set()
