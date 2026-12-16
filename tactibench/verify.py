"""Tier B: find windows on tracking, sample hits and near-misses, score the labels."""

import hashlib
import json
import random

import numpy as np

from .corpus import CORPUS, ROOT
from .tracking import HZ, View, load
from .tracking_detectors import RULES

OUT = ROOT / "results" / "tier_b"
CLIPS = ROOT / "public" / "verify" / "clips.json"
SEED = 2026
PAD = 3  # seconds shown before and after a window
LONGEST = 15  # seconds of window shown at most
# Clips are drawn only from these three matches, a designated review subset chosen so two of the
# three don't involve Düsseldorf. It is not a clean held-out split: no tuning log was kept, and these
# matches were also in an earlier (unlabelled, discarded) sample.
ATTRIBUTION = ("Positions from the IDSSE dataset: Bassek, Rein, Weber & Memmert (2025), An integrated dataset of "
               "spatiotemporal and event data in elite soccer, Scientific Data 12:195, "
               "https://doi.org/10.1038/s41597-025-04505-y. Licence CC BY 4.0 "
               "(https://creativecommons.org/licenses/by/4.0/). Changed by TactiBench: resampled from 25 to 5 Hz, "
               "rotated so the labelled team attacks left to right, rounded to 0.1 m, cut into short clips.")
REVIEW_MATCHES = ("J03WMX", "J03WN1", "J03WR9")


def overlaps(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def find(pattern, matches=REVIEW_MATCHES):
    rule, looser = RULES[pattern]
    hits, near = [], []
    for match in matches:
        m = load(match)
        views = {side: View(m, side) for side in ("home", "away")}
        found = {side: rule(v) for side, v in views.items()}
        every_hit = found["home"] + found["away"]
        for side, v in views.items():
            # a near-miss must not overlap any hit of this pattern in the match, for either team
            loose = [w for w in rule(v, **looser) if not any(overlaps(w, h) for h in every_hit)]
            for kind, windows, bucket in (("hit", found[side], hits), ("near_miss", loose, near)):
                for start, end in windows:
                    bucket.append({"pattern": pattern, "kind": kind, "match": match, "side": side, "team": v.team,
                                   "period": int(v.period[start]), "start": int(start), "end": int(end),
                                   "clock": round(float(v.t[start]), 1),
                                   "seconds": round(float(v.t[end] - v.t[start]), 1),
                                   "truncated": bool(v.t[end] - v.t[start] > LONGEST)})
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


def sample(patterns, hits_each=5, near_each=2, seed=SEED):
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


def sample_id(chosen, rubric, clips):
    """A short fingerprint of everything a rater sees and what is scored: the windows with their class,
    the definitions shown, and the positions played back. Change any of it and the id changes."""
    key = json.dumps({"windows": [[w["clip"], w["pattern"], w["kind"], w["match"], w["side"], w["start"], w["end"]]
                                  for w in chosen],
                      "rubric": rubric, "clips": clips}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(key.encode()).hexdigest()[:12]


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
    rubric = definitions(patterns)
    clips = [clip(w) for w in chosen]
    sid = sample_id(chosen, rubric, clips)
    teams = {}
    for w in chosen:
        teams[w["team"]] = teams.get(w["team"], 0) + 1
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample.json").write_text(json.dumps({
        "sample": sid, "seed": SEED, "review_matches": list(REVIEW_MATCHES),
        "clips_per_team": dict(sorted(teams.items(), key=lambda kv: -kv[1])),
        "counts": counts, "windows": chosen}, indent=2) + "\n")
    CLIPS.parent.mkdir(parents=True, exist_ok=True)
    CLIPS.write_text(json.dumps({
        "sample": sid,
        "attribution": ATTRIBUTION,
        "definitions": rubric,
        "clips": clips,
    }, separators=(",", ":")))
    return counts, chosen


def refresh():
    """Re-embed the current definitions without redrawing: same windows and positions, new rubric and id.
    Only for before anyone has labelled; labels made against the old id will be refused."""
    sample = json.loads((OUT / "sample.json").read_text())
    shown = json.loads(CLIPS.read_text())
    rubric = definitions(list(shown["definitions"]))
    sid = sample_id(sample["windows"], rubric, shown["clips"])
    sample["sample"] = shown["sample"] = sid
    shown["definitions"] = rubric
    (OUT / "sample.json").write_text(json.dumps(sample, indent=2) + "\n")
    CLIPS.write_text(json.dumps(shown, separators=(",", ":")))
    return sid


# --- scoring the labels ------------------------------------------------------

def kappa(a, b):
    """Cohen's kappa on yes/no answers. None when it is undefined (no pairs, or chance agreement is total)."""
    pairs = list(zip(a, b))
    if not pairs:
        return None
    n = len(pairs)
    seen = sum(x == y for x, y in pairs) / n
    p_yes = sum(x == "yes" for x, _ in pairs) / n * sum(y == "yes" for _, y in pairs) / n
    p_no = sum(x == "no" for x, _ in pairs) / n * sum(y == "no" for _, y in pairs) / n
    chance = p_yes + p_no
    return round((seen - chance) / (1 - chance), 3) if chance < 1 else None


def verdict(answers, min_votes=2):
    """A clip is decided only when at least min_votes raters gave it a yes or a no.
    All of those yes -> confirmed; any no -> rejected; otherwise (too few votes, or an unsure) -> unclear."""
    votes = [a for a in answers if a in ("yes", "no")]
    if len(votes) < min_votes or "unsure" in answers:
        return "unclear"
    return "rejected" if "no" in votes else "confirmed"


def mean_kappa(raters, names, clips):
    """Average Cohen's kappa over every pair of raters, on clips both answered yes or no."""
    values, rated = [], 0
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = [c for c in clips if raters[a].get(c) in ("yes", "no") and raters[b].get(c) in ("yes", "no")]
            rated = max(rated, len(both))
            k = kappa([raters[a][c] for c in both], [raters[b][c] for c in both])
            if k is not None:
                values.append(k)
    return (round(sum(values) / len(values), 3) if values else None), rated


def score(min_raters=2, labels=None, save=True):
    sample = json.loads((OUT / "sample.json").read_text())
    windows = {w["clip"]: w for w in sample["windows"]}
    raters = {}
    for path in sorted((labels or OUT / "labels").glob("*.json")):
        data = json.loads(path.read_text())
        if data.get("sample") != sample["sample"]:
            raise SystemExit(f"{path.name} labels a different sample ({data.get('sample')}), not {sample['sample']}")
        raters[data["rater"]] = data["labels"]
    names = sorted(raters)
    report = {"sample": sample["sample"], "raters": names, "min_raters": min_raters, "patterns": {}}
    for pattern in sorted({w["pattern"] for w in windows.values()}):
        clips = [c for c, w in windows.items() if w["pattern"] == pattern]
        row = {}
        for kind in ("hit", "near_miss"):
            ids = [c for c in clips if windows[c]["kind"] == kind]
            verdicts = [verdict([raters[r].get(c) for r in names if raters[r].get(c)], min_raters) for c in ids]
            row[kind] = {"windows": len(ids), **{v: verdicts.count(v) for v in ("confirmed", "rejected", "unclear")},
                         "answered_by_all": sum(all(raters[r].get(c) for r in names) for c in ids) if names else 0}
        decided = row["hit"]["confirmed"] + row["hit"]["rejected"]
        # precision over the hits at least min_raters people decided; the rest are reported as unclear
        row["precision"] = round(row["hit"]["confirmed"] / decided, 3) if decided else None
        row["decided_hits"] = decided
        row["kappa"], row["rated_by_a_pair"] = mean_kappa(raters, names, clips) if len(names) >= 2 else (None, 0)
        report["patterns"][pattern] = row
    report["kappa"] = mean_kappa(raters, names, list(windows))[0] if len(names) >= 2 else None
    if save:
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
                "dataset": "idsse", "matches": len(REVIEW_MATCHES), "hits_found": c["hits"],
                "review_matches": list(REVIEW_MATCHES),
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
