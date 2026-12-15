from tactibench.contested import (counterpress_recovery_wyscout, cross_wyscout, high_turnover_opta, kappa,
                                  progressive_opta, progressive_wyscout, through_pass_wyscout)


def a_pass(pid, start, end, outcome=None, kind=None, team="A", t="00:00:01.000"):
    p = {"end_location": end}
    if outcome:
        p["outcome"] = {"name": outcome}
    if kind:
        p["type"] = {"name": kind}
    return {"id": pid, "type": {"name": "Pass"}, "location": start, "pass": p, "team": {"name": team},
            "period": 1, "timestamp": t}


def test_progressive_rules_disagree():
    deep = a_pass("deep", [20, 40], [55, 40])       # 30+ m in our own half, but starts in our defensive third
    short = a_pass("short", [100, 40], [108, 40])   # 7 m in their half, but 40% closer to goal
    evs = [deep, short]
    assert progressive_wyscout(evs) == {"deep"}
    assert progressive_opta(evs) == {"short"}


def test_opta_needs_a_completed_pass():
    evs = [a_pass("lost", [60, 40], [100, 40], outcome="Incomplete")]
    assert progressive_opta(evs) == set()
    assert progressive_wyscout(evs) == {"lost"}


def test_wyscout_cross_skips_set_pieces_and_central_starts():
    evs = [a_pass("open", [100, 5], [110, 40]),
           a_pass("corner", [120, 0], [110, 40], kind="Corner"),
           a_pass("central", [100, 40], [110, 45])]
    assert cross_wyscout(evs) == {"open"}


def test_through_pass_needs_eight_visible_defenders():
    evs = [a_pass("p", [60, 40], [100, 40])]
    line = [{"location": [80, 10 + 8 * i], "teammate": False, "keeper": False} for i in range(8)]
    assert through_pass_wyscout(evs, {"p": line}) == {"p"}
    assert through_pass_wyscout(evs, {"p": line[:7]}) == set()


def test_kappa():
    pool = set(range(10))
    assert kappa({1, 2}, {1, 2}, pool) == 1.0
    assert kappa(set(), set(), set()) is None


def possession(n, team, first_type, location, t):
    return {"id": f"e{n}", "possession": n, "possession_team": {"name": team}, "team": {"name": team},
            "type": {"name": first_type}, "location": location, "period": 1, "timestamp": t}


def test_high_turnover_goal_line_reading_is_wider():
    evs = [possession(1, "B", "Carry", [50, 40], "00:00:01.000"),
           # 77 m down the pitch, 4 from the touchline: under 40 m from the goal line, over 40 m from the goal
           possession(2, "A", "Ball Recovery", [88, 4], "00:00:05.000")]
    assert high_turnover_opta(evs) == set()
    assert high_turnover_opta(evs, goal_line=True) == {2}


def test_counterpress_recovery_counts_quick_regains_only():
    evs = [a_pass("a1", [50, 40], [60, 40], team="A", t="00:00:01.000"),
           a_pass("b1", [60, 40], [70, 40], team="B", t="00:00:03.000"),
           a_pass("a2", [50, 40], [60, 40], team="A", t="00:00:06.000"),
           a_pass("b2", [60, 40], [70, 40], team="B", t="00:00:10.000"),
           a_pass("a3", [50, 40], [60, 40], team="A", t="00:00:20.000")]
    # A loses it at 3 s and has it back at 6 s; B loses it at 6 s and is back at 10 s; A loses it at 10 s, back at 20 s
    assert counterpress_recovery_wyscout(evs) == {("A", 1, 3.0), ("B", 1, 6.0)}
