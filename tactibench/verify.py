"""Tier B: find windows on tracking, sample hits and near-misses, score the labels."""

import json
import random

import numpy as np

from .corpus import CORPUS, ROOT
from .tracking import HZ, MATCHES, View, load
from .tracking_detectors import RULES

OUT = ROOT / "results" / "tier_b"
CLIPS = ROOT / "public" / "verify" / "clips.json"
SEED = 2026
PAD = 3  # seconds shown before and after a window
LONGEST = 15  # seconds of window shown at most


def overlaps(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def find(pattern):
    rule, looser = RULES[pattern]
    hits, near = [], []
    for match in MATCHES:
        m = load(match)
        for side in ("home", "away"):
            v = View(m, side)
            found = rule(v)
            loose = [w for w in rule(v, **looser) if not any(overlaps(w, h) for h in found)]
            for kind, windows, bucket in (("hit", found, hits), ("near_miss", loose, near)):
                for start, end in windows:
                    bucket.append({"pattern": pattern, "kind": kind, "match": match, "side": side, "team": v.team,
                                   "period": int(v.period[start]), "start": int(start), "end": int(end),
                                   "clock": round(float(v.t[start]), 1), "seconds": round((end - start + 1) / HZ, 1)})
    return hits, near


def spread(windows, k, rng):
    """Pick k windows, taking matches in turn so no single match dominates."""
    by_match = {}
    for w in rng.sample(windows, len(windows)):
        by_match.setdefault(w["match"], []).append(w)
    order = rng.sample(sorted(by_match), len(by_match))
    picked = []
    while len(picked) < k and any(by_match.values()):
        for match in order:
            if by_match[match] and len(picked) < k:
                picked.append(by_match[match].pop())
    return picked


def sample(patterns, hits_each=5, near_each=1, seed=SEED):
    rng = random.Random(seed)
    counts, chosen = {}, []
    for pattern in patterns:
        hits, near = find(pattern)
        counts[pattern] = {"hits": len(hits), "near_misses": len(near)}
        chosen += spread(hits, hits_each, rng) + spread(near, near_each, rng)
    rng.shuffle(chosen)
    for i, w in enumerate(chosen, 1):
        w["clip"] = f"c{i:03d}"
    return counts, chosen


def clip(w):
    m = load(w["match"])
    v = View(m, w["side"])
    a = max(w["start"] - PAD * HZ, 0)
    b = min(w["end"], w["start"] + LONGEST * HZ) + PAD * HZ
    b = min(b, len(v.t) - 1)
    while v.period[b] != v.period[w["start"]]:
        b -= 1
    while v.period[a] != v.period[w["start"]]:
        a += 1

    def pts(arr):
        return [[None if np.isnan(x) else round(float(x), 1) for x in row.ravel()] for row in arr[a:b + 1]]

    side = w["side"]
    other = "away" if side == "home" else "home"
    return {
        "clip": w["clip"], "pattern": w["pattern"], "hz": HZ,
        "window": [w["start"] - a, min(w["end"], w["start"] + LONGEST * HZ) - a],
        "ball": pts(v.ball), "us": pts(v.us), "opp": pts(v.opp),
        "us_keeper": m[f"{side}_keeper"].tolist(), "opp_keeper": m[f"{other}_keeper"].tolist(),
        "holder": v.holder[a:b + 1].tolist(),
    }


def definitions(patterns):
    out = {}
    for p in patterns:
        entry = json.loads((CORPUS / "entries" / f"{p}.json").read_text())
        out[p] = {"title": entry["title"], "text": entry["definition"]["text"]}
    return out


def build(patterns, **options):
    counts, chosen = sample(patterns, **options)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample.json").write_text(json.dumps({"seed": SEED, "counts": counts, "windows": chosen}, indent=2) + "\n")
    CLIPS.parent.mkdir(parents=True, exist_ok=True)
    CLIPS.write_text(json.dumps({
        "attribution": "Positions from the IDSSE dataset (Bassek, Rein, Weber & Memmert 2025, Scientific Data 12:195), CC BY 4.0.",
        "definitions": definitions(patterns),
        "clips": [clip(w) for w in chosen],
    }, separators=(",", ":")))
    return counts, chosen


# --- scoring the labels ------------------------------------------------------

def kappa(a, b):
    pairs = [(x, y) for x, y in zip(a, b)]
    if not pairs:
        return None
    seen = sum(x == y for x, y in pairs) / len(pairs)
    p_yes = (sum(x == "yes" for x, _ in pairs) / len(pairs)) * (sum(y == "yes" for _, y in pairs) / len(pairs))
    p_no = (sum(x == "no" for x, _ in pairs) / len(pairs)) * (sum(y == "no" for _, y in pairs) / len(pairs))
    chance = p_yes + p_no
    return round((seen - chance) / (1 - chance), 3) if chance < 1 else 1.0


def score():
    windows = {w["clip"]: w for w in json.loads((OUT / "sample.json").read_text())["windows"]}
    raters = {}
    for path in sorted((OUT / "labels").glob("*.json")):
        data = json.loads(path.read_text())
        raters[data["rater"]] = data["labels"]
    names = sorted(raters)
    report = {"raters": names, "patterns": {}}
    for pattern in sorted({w["pattern"] for w in windows.values()}):
        clips = [c for c, w in windows.items() if w["pattern"] == pattern]
        row = {}
        for kind in ("hit", "near_miss"):
            ids = [c for c in clips if windows[c]["kind"] == kind]
            yes = [c for c in ids if all(raters[r].get(c) == "yes" for r in names)]
            row[kind] = {"windows": len(ids), "all_raters_yes": len(yes)}
        hits = row["hit"]["windows"]
        row["precision"] = round(row["hit"]["all_raters_yes"] / hits, 3) if hits and names else None
        if len(names) >= 2:
            both = [c for c in clips if all(raters[r].get(c) in ("yes", "no") for r in names[:2])]
            row["kappa"] = kappa([raters[names[0]][c] for c in both], [raters[names[1]][c] for c in both])
            row["agreed_windows"] = len(both)
        report["patterns"][pattern] = row
    if len(names) >= 2:
        both = [c for c in windows if all(raters[r].get(c) in ("yes", "no") for r in names[:2])]
        report["kappa"] = kappa([raters[names[0]][c] for c in both], [raters[names[1]][c] for c in both])
    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def update_entry(pattern, change):
    path = CORPUS / "entries" / f"{pattern}.json"
    entry = json.loads(path.read_text())
    change(entry["evidence"])
    path.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")


def record_sample(counts, chosen):
    for pattern, c in counts.items():
        mine = [w for w in chosen if w["pattern"] == pattern]

        def change(evidence, c=c, mine=mine):
            evidence["verification"] = {
                "dataset": "idsse", "matches": len(MATCHES), "hits_found": c["hits"],
                "hits_sampled": sum(w["kind"] == "hit" for w in mine),
                "near_misses_sampled": sum(w["kind"] == "near_miss" for w in mine),
                "sample_file": "results/tier_b/sample.json",
                "raters": [], "precision": None, "kappa": None, "report_file": None,
            }
        update_entry(pattern, change)


def record_agreement(report):
    for pattern, row in report["patterns"].items():
        def change(evidence, row=row):
            v = evidence["verification"]
            v["raters"] = report["raters"]
            v["precision"] = row["precision"]
            v["kappa"] = row.get("kappa")
            v["report_file"] = "results/tier_b/report.json"
        update_entry(pattern, change)
