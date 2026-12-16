"""Tier B tracking rules: run each one over three IDSSE games and count what it finds."""

import json

from .corpus import CORPUS, ROOT
from .tracking import View, load
from .tracking_detectors import RULES

OUT = ROOT / "results" / "tier_b" / "counts.json"
# Three games we picked, two of them without Düsseldorf. Not a held-out split: no tuning log was kept.
GAMES = ("J03WMX", "J03WN1", "J03WR9")


def count(patterns=None, games=GAMES):
    patterns = patterns or list(RULES)
    found = dict.fromkeys(patterns, 0)
    for game in games:
        m = load(game)
        views = [View(m, side) for side in ("home", "away")]
        for pattern in patterns:
            rule, _ = RULES[pattern]
            found[pattern] += sum(len(rule(v)) for v in views)
    return {"dataset": "idsse", "games": list(games), "counts": found}


def save(report):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2) + "\n")


def record(report):
    for pattern, hits in report["counts"].items():
        path = CORPUS / "entries" / f"{pattern}.json"
        entry = json.loads(path.read_text())
        entry["evidence"]["verification"] = {
            "dataset": report["dataset"], "matches": len(report["games"]), "games": report["games"],
            "hits_found": hits, "counts_file": "results/tier_b/counts.json",
        }
        path.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
