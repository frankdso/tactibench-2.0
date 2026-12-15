import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "statsbomb"
RAW = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

WORLD_CUP_2022 = (43, 106)
EURO_2020 = (55, 43)


def fetch(path):
    local = DATA / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {path}")
        with urllib.request.urlopen(f"{RAW}/{path}") as response:
            local.write_bytes(response.read())
    return json.loads(local.read_text())


def matches(competition):
    competition_id, season_id = competition
    return fetch(f"matches/{competition_id}/{season_id}.json")


def events(match_id):
    return fetch(f"events/{match_id}.json")


def clock(event):
    """Seconds since the start of the event's period."""
    h, m, s = event["timestamp"].split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def name(event, *path):
    """event['pass']['type']['name'] -> name(event, 'pass', 'type'), or None if any part is missing."""
    value = event
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
        if value is None:
            return None
    return value.get("name") if isinstance(value, dict) else value
