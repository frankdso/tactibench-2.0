"""Tier C hard set: moments where rival readings of one idea disagree, for people to rule on.

Cases are drawn once from dev (seed 2026) and stored as identifiers only (match id, event id, period and
clock), never StatsBomb's data itself. Reviewers answer, for each case, whether it is an instance of the
idea: yes, no, or depends (the answer turns on which definition you take, or sits on a threshold). Rulings
go in results/tier_c/rulings/<reviewer>.json; the readings' own answers are hidden until a reviewer has ruled.
"""

import hashlib
import json
import random
from collections import Counter

from .corpus import ROOT

OUT = ROOT / "results" / "tier_c"
SET_FILE = OUT / "hard_set.json"
RULINGS = OUT / "rulings"
SEED = 2026
PER_GROUP = 3
ANSWERS = {"yes", "no", "depends"}

QUESTIONS = {
    "progressive_pass": "Is this a progressive pass?",
    "cross": "Is this a cross?",
    "cutback": "Is this a cutback?",
    "through_ball": "Is this a through ball?",
    "high_regain": "Is this a high regain (ball won high up the pitch)?",
    "recovery": "Is this a ball recovery?",
    "counterattack": "Is this possession a counter-attack?",
    "counterpress": "Did the team that lost the ball counterpress?",
}


def event_for(group, key, evs, possession_first):
    """The StatsBomb event a reviewer should look at for one item of a group."""
    if isinstance(key, str):
        return next(e for e in evs if e["id"] == key)
    if isinstance(key, tuple):
        from .contested import gains_control, team
        from .statsbomb import clock

        who, period, t = key
        return next(e for e in evs if e["period"] == period and gains_control(e)
                    and team(e) != who and round(clock(e), 2) == t)
    if key in possession_first:
        return possession_first[key]
    return next(e for e in evs if e.get("possession") == key)


def draw(split="dev", per_group=PER_GROUP, seed=SEED):
    from .contested import GROUPS, NEEDS_FRAMES, possession_starts
    from .splits import match_ids
    from .statsbomb import events, freeze_frames

    rng = random.Random(seed)
    disagreements = {g: [] for g in GROUPS}
    for match_id in match_ids(split):
        evs = events(match_id)
        frames = freeze_frames(match_id)
        firsts = {p: first for p, first, _ in possession_starts(evs)}
        for group, (_, pool, rules) in GROUPS.items():
            found = {n: (r(evs, frames) if r in NEEDS_FRAMES else r(evs)) for n, r in rules.items()}
            items = set().union(*found.values())
            for key in sorted(items, key=str):
                says = {n: key in f for n, f in found.items()}
                if len(set(says.values())) > 1:
                    e = event_for(group, key, evs, firsts)
                    disagreements[group].append({
                        "match_id": match_id, "event_id": e["id"], "period": e["period"],
                        "clock": e["timestamp"][:8], "readings": says,
                    })

    cases = []
    for group, found in disagreements.items():
        # spread the draw over the different ways the readings split
        by_split = {}
        for case in found:
            by_split.setdefault(tuple(sorted(n for n, v in case["readings"].items() if v)), []).append(case)
        picked, splits = [], sorted(by_split)
        while len(picked) < per_group and any(by_split.values()):
            for s in splits:
                if by_split[s] and len(picked) < per_group:
                    picked.append(by_split[s].pop(rng.randrange(len(by_split[s]))))
        picked.sort(key=lambda c: (c["match_id"], c["period"], c["clock"]))
        cases += [{"case": f"{group}_{i + 1}", "group": group, "question": QUESTIONS[group], **c}
                  for i, c in enumerate(picked)]

    payload = {"split": split, "seed": seed, "per_group": per_group, "cases": cases,
               "disagreements_found": {g: len(f) for g, f in disagreements.items()}}
    payload = {"set": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12], **payload}
    OUT.mkdir(parents=True, exist_ok=True)
    SET_FILE.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def load_rulings(folder, set_id):
    out = {}
    for path in sorted(folder.glob("*.json")) if folder.exists() else []:
        data = json.loads(path.read_text())
        if data.get("set") != set_id:
            raise SystemExit(f"{path.name} rules on a different hard set ({data.get('set')}), not {set_id}")
        out[data["reviewer"]] = data["rulings"]
    return out


def score(folder=RULINGS):
    hard = json.loads(SET_FILE.read_text())
    rulings = load_rulings(folder, hard["set"])
    groups = {}
    for case in hard["cases"]:
        g = groups.setdefault(case["group"], {"cases": 0, "ruled": 0, "boundary": 0, "agree": Counter(),
                                              "decided": 0})
        g["cases"] += 1
        answers = [r[case["case"]]["answer"] for r in rulings.values() if case["case"] in r]
        if not answers:
            continue
        g["ruled"] += 1
        if "depends" in answers:
            g["boundary"] += 1
        votes = Counter(a for a in answers if a != "depends")
        if votes and votes.most_common(1)[0][1] > len(answers) / 2:
            majority = votes.most_common(1)[0][0] == "yes"
            g["decided"] += 1
            for name, says in case["readings"].items():
                g["agree"][name] += says == majority
    out = {}
    for name, g in groups.items():
        top = g["agree"].most_common()
        best = [n for n, c in top if c == top[0][1]] if top else []
        out[name] = {"cases": g["cases"], "ruled": g["ruled"], "boundary": g["boundary"], "decided": g["decided"],
                     "agreement": dict(g["agree"]), "favoured": ", ".join(best) if g["decided"] else None}
    return {"set": hard["set"], "seed": hard["seed"], "cases": len(hard["cases"]),
            "ruled": sum(g["ruled"] for g in out.values()), "reviewers": sorted(rulings), "groups": out}


def check_rulings(body, hard):
    """Problems with a rulings file sent by a reviewer, or [] if it's fine."""
    if not isinstance(body, dict):
        return ["send a JSON object"]
    problems = []
    if body.get("set") != hard["set"]:
        problems.append(f"these rulings are for hard set {body.get('set')}, the current one is {hard['set']}")
    if not isinstance(body.get("reviewer"), str) or not body["reviewer"].strip():
        problems.append("reviewer needs a name")
    rulings = body.get("rulings")
    if not isinstance(rulings, dict) or not rulings:
        return problems + ["rulings should be an object of case -> {answer, note}"]
    known = {c["case"] for c in hard["cases"]}
    for case, r in rulings.items():
        if case not in known:
            problems.append(f"not in this hard set: {case}")
        elif not isinstance(r, dict) or r.get("answer") not in ANSWERS:
            problems.append(f"{case}: answer must be yes, no or depends")
        elif not isinstance(r.get("note", ""), str):
            problems.append(f"{case}: note must be text")
    return problems


def scene(case):
    """What a reviewer sees: the event and, where 360 data has it, the players around it, as a sketch scene
    (0-1 coordinates, attacking left to right). Built from the local StatsBomb download, never stored."""
    from .statsbomb import EURO_2020, WORLD_CUP_2022, events, freeze_frames, matches, name

    games = {m["match_id"]: m for comp in (WORLD_CUP_2022, EURO_2020) for m in matches(comp)}
    game = games.get(case["match_id"])
    evs = events(case["match_id"])
    e = next(x for x in evs if x["id"] == case["event_id"])
    frame = freeze_frames(case["match_id"]).get(e["id"], [])

    def pt(loc):
        return {"x": round(min(max(loc[0] / 120, 0), 1), 4), "y": round(min(max(loc[1] / 80, 0), 1), 4)}

    markers, arrows = [], []
    if "location" in e:
        markers.append({"marker_id": "actor", "team": "us", "at": pt(e["location"]), "label": e["type"]["name"]})
    for i, p in enumerate(frame):
        if p.get("actor"):
            continue
        markers.append({"marker_id": f"p{i}", "team": "us" if p["teammate"] else "opponent", "at": pt(p["location"]),
                        "label": "keeper" if p.get("keeper") else None})
    kind = e["type"]["name"].lower()
    end = (e.get(kind) or {}).get("end_location") if kind in ("pass", "carry", "shot") else None
    if "location" in e:
        markers.append({"marker_id": "ball", "team": "ball", "at": pt(end or e["location"])})
    if end and "location" in e:
        arrows.append({"arrow_id": "move", "kind": "pass" if kind == "pass" else "movement",
                       "from": pt(e["location"]), "to": pt(end), "order": 1})
    markers = [{k: v for k, v in m.items() if v is not None} for m in markers]
    detail = [name(e, "pass", "type"), name(e, "pass", "height"), name(e, "pass", "outcome"),
              name(e, "play_pattern")]
    return {
        "case": case["case"],
        "match": f"{game['home_team']['home_team_name']} v {game['away_team']['away_team_name']}" if game else str(case["match_id"]),
        "what": f"{e['type']['name']} by {e['team']['name']}, minute {e['minute']}:{e['second']:02d}",
        "detail": ", ".join(d for d in detail if d),
        "players_shown": len(frame),
        "scene": {"caption": "", "markers": markers or [{"marker_id": "none", "team": "ball", "at": {"x": 0.5, "y": 0.5}}],
                  "arrows": arrows, "zones": []},
    }
