from .statsbomb import EURO_2020, WORLD_CUP_2022, matches

# Tune on dev only. Test is run once per detector, after its rule is frozen.
# Euro 2020 is a second held-out set from a different tournament.


def match_ids(split):
    if split == "dev":
        return sorted(m["match_id"] for m in matches(WORLD_CUP_2022) if m["competition_stage"]["name"] == "Group Stage")
    if split == "test":
        return sorted(m["match_id"] for m in matches(WORLD_CUP_2022) if m["competition_stage"]["name"] != "Group Stage")
    if split == "euro2020":
        return sorted(m["match_id"] for m in matches(EURO_2020))
    raise ValueError(f"unknown split {split}")


SPLITS = ["dev", "test", "euro2020"]
HELD_OUT = ["test", "euro2020"]
