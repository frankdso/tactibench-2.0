"""What StatsBomb labelled. Only the scorer reads these; detectors never do."""

import copy

from .statsbomb import name


def counterpress(events):
    return {e["id"] for e in events if e.get("counterpress")}


def pass_flag(key):
    def read(events):
        return {e["id"] for e in events if e.get("pass", {}).get(key)}
    return read


def through_ball(events):
    return {e["id"] for e in events if name(e, "pass", "technique") == "Through Ball"}


def play_pattern(pattern):
    def read(events):
        return {e["possession"] for e in events if name(e, "play_pattern") == pattern}
    return read


FLAGS = {
    "counterpress": counterpress,
    "cross_sb": pass_flag("cross"),
    "cutback_sb": pass_flag("cut_back"),
    "switch_sb": pass_flag("switch"),
    "through_ball": through_ball,
    "pass_shot_assist": pass_flag("shot_assist"),
    "counterattack_sb": play_pattern("From Counter"),
    "phase_from_corner": play_pattern("From Corner"),
}

# Fields that are labels (or point straight at them). Stripped in the leak test.
LABELS = {
    None: ["counterpress", "play_pattern"],
    "pass": ["cross", "cut_back", "switch", "technique", "shot_assist", "goal_assist", "assisted_shot_id"],
    "shot": ["key_pass_id"],
}


def without_labels(events):
    clean = copy.deepcopy(events)
    for e in clean:
        for section, keys in LABELS.items():
            target = e if section is None else e.get(section, {})
            for key in keys:
                target.pop(key, None)
    return clean
