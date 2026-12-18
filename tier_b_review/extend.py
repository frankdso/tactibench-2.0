"""Draw 22 extra Tier B windows (16 strict hits + 6 near-misses) that do not overlap the original 98.

Run from clip_extension/work:  python3 ../extend.py
The original sample is rebuilt first and checked against results/tier_b/sample.json, so we know the
extension is drawn against the same detector outputs the 98 clips came from.
"""
import json
import random
import sys

sys.path.insert(0, ".")
from tactibench import verify as V  # noqa: E402

EXT_SEED = 2027
N_HITS, N_NEAR = 16, 6

orig = json.loads((V.OUT / "sample.json").read_text())
patterns = list(orig["counts"])
key = lambda w: (w["pattern"], w["match"], w["side"], w["start"], w["end"])
used = {key(w) for w in orig["windows"]}

# 1. determinism check: redraw the original sample and compare
counts, redraw = V.sample(patterns)
same = [key(w) for w in redraw] == [key(w) for w in orig["windows"]]
print("original sample reproduced exactly:", same, len(redraw))
if not same:
    sys.exit("detectors no longer give the original windows; stop before drawing an extension")

# 2. candidate pools, minus anything already sampled or overlapping a sampled window
rng = random.Random(EXT_SEED)
pool = {}
for p in patterns:
    hits, near = V.find(p)
    taken = [w for w in orig["windows"] if w["pattern"] == p]
    free = lambda ws: [w for w in ws if key(w) not in used and
                       not any(w["match"] == t["match"] and w["side"] == t["side"] and V.overlaps(
                           (w["start"], w["end"]), (t["start"], t["end"])) for t in taken)]
    pool[p] = (free(hits), free(near))

# 3. allocation: one hit per rule, 2 extra hits and 6 near-misses on seeded-random rules
hit_rules = patterns + rng.sample(patterns, N_HITS - len(patterns))
near_rules = rng.sample([p for p in patterns if pool[p][1]], N_NEAR)
chosen = []
for p in hit_rules:
    chosen += V.spread(pool[p][0], 1, rng) if pool[p][0] else []
    if not pool[p][0]:
        print("WARN no free hit for", p)
for p in near_rules:
    chosen += V.spread(pool[p][1], 1, rng)
for w in chosen:
    pool_hits = [x for x in chosen if key(x) == key(w)]
rng.shuffle(chosen)
for i, w in enumerate(chosen, len(orig["windows"]) + 1):
    w["clip"] = f"c{i:03d}"
    w["batch"] = "extension"

assert len({key(w) for w in chosen}) == len(chosen) and not ({key(w) for w in chosen} & used)
rubric = V.definitions(patterns)
clips = [V.clip(w) for w in chosen]
sid = V.sample_id(chosen, rubric, clips)
teams = {}
for w in chosen:
    teams[w["team"]] = teams.get(w["team"], 0) + 1

out = {"sample": sid, "parent_sample": orig["sample"], "seed": EXT_SEED, "parent_seed": orig["seed"],
       "review_matches": list(V.REVIEW_MATCHES),
       "design": "16 hits + 6 near-misses: one hit per rule (14), 2 extra hits and 6 near-misses on seeded-random rules; "
                 "excludes every window in the parent sample and anything overlapping one",
       "clips_per_team": dict(sorted(teams.items(), key=lambda kv: -kv[1])), "windows": chosen}
open("../extension_sample.json", "w").write(json.dumps(out, indent=2) + "\n")
open("../extension_clips.json", "w").write(json.dumps(
    {"sample": sid, "attribution": V.ATTRIBUTION, "definitions": rubric, "clips": clips}, separators=(",", ":")))
print("extension sample", sid, "windows", len(chosen),
      "hits", sum(w["kind"] == "hit" for w in chosen), "near", sum(w["kind"] == "near_miss" for w in chosen))
print("by match", {m: sum(w["match"] == m for w in chosen) for m in V.REVIEW_MATCHES})
