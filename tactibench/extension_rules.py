"""Reference predicates for the source-grounded single-event corpus extension."""

from .contested import in_penalty_area
from .statsbomb import name


def start(event):
    return event.get("location", [])


def end(event):
    kind = name(event, "type").lower()
    return event.get(kind, {}).get("end_location", [])


def starts_in_box(event):
    point = start(event)
    return len(point) >= 2 and in_penalty_area(*point[:2])


def ends_in_box(event):
    point = end(event)
    return len(point) >= 2 and in_penalty_area(*point[:2])


def moves_backward(event):
    return bool(start(event) and end(event) and end(event)[0] < start(event)[0])


def starts_before_halfway(event):
    return bool(start(event) and start(event)[0] < 60)


def ends_past_halfway(event):
    return bool(end(event) and end(event)[0] > 60)


def completed(event):
    return name(event, "pass", "outcome") is None


def field(*path, equals):
    return lambda event: name(event, *path) == equals


def select(event_type, *conditions):
    def rule(events):
        return {
            event["id"]
            for event in events
            if name(event, "type") == event_type
            and all(condition(event) for condition in conditions)
        }

    return rule


def pressured(event):
    return event.get("under_pressure") is True


def free_kick_on_target(event):
    return name(event, "shot", "outcome") in {"Goal", "Saved"}


RULES = {
    "direct_free_kick_on_target": (
        select("Shot", field("shot", "type", equals="Free Kick"), free_kick_on_target), "shot"),
    "headed_shot_from_corner": (
        select("Shot", field("shot", "body_part", equals="Head"),
               field("play_pattern", equals="From Corner")), "shot"),
    "blocked_open_play_box_shot": (
        select("Shot", field("shot", "type", equals="Open Play"), starts_in_box,
               field("shot", "outcome", equals="Blocked")), "shot"),
    "aerial_clearance": (
        select("Clearance", field("clearance", "aerial_won", equals=True)), "clearance"),
    "goal_saving_block": (
        select("Block", field("block", "save_block", equals=True)), "block"),
    "carry_into_penalty_area": (
        select("Carry", lambda event: len(start(event)) >= 2 and not starts_in_box(event),
               ends_in_box), "carry"),
    "carry_across_halfway": (
        select("Carry", starts_before_halfway, ends_past_halfway), "carry"),
    "completed_keeper_throw": (
        select("Pass", field("position", equals="Goalkeeper"),
               field("pass", "body_part", equals="Keeper Arm"), completed), "pass"),
    "goal_kick_beyond_halfway": (
        select("Pass", field("pass", "type", equals="Goal Kick"), ends_past_halfway), "pass"),
    "retained_backward_throw_in": (
        select("Pass", field("pass", "type", equals="Throw-in"), completed, moves_backward), "pass"),
    "forward_interception_pass": (
        select("Pass", field("pass", "type", equals="Interception"), completed,
               lambda event: bool(start(event) and end(event) and end(event)[0] > start(event)[0])), "pass"),
    "pressured_retention_backpass": (
        select("Pass", lambda event: name(event, "pass", "type") is None, pressured,
               completed, moves_backward), "pass"),
    "ground_pass_into_penalty_area": (
        select("Pass", lambda event: name(event, "pass", "type") is None,
               field("pass", "height", equals="Ground Pass"), completed,
               lambda event: len(start(event)) >= 2 and not starts_in_box(event), ends_in_box), "pass"),
    "dummy_pass_retained": (
        select("Pass", field("pass", "body_part", equals="No Touch"), completed), "pass"),
    "completed_inswinging_corner": (
        select("Pass", field("pass", "type", equals="Corner"),
               field("pass", "technique", equals="Inswinging"), completed), "pass"),
}
