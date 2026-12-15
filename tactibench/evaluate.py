import json
from datetime import datetime, timezone

from .corpus import CORPUS, ROOT
from .detectors import DETECTORS, NEEDS_FRAMES
from .flags import FLAGS
from .splits import match_ids
from .statsbomb import events, freeze_frames

RESULTS = ROOT / "results"


def score(found, truth):
    hits = len(found & truth)
    precision = hits / len(found) if found else 0.0
    recall = hits / len(truth) if truth else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"flags": len(truth), "found": len(found), "hits": hits,
            "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}


def run(pattern, split, **options):
    detect, flags = DETECTORS[pattern], FLAGS[pattern]
    found, truth, per_match = set(), set(), []
    for match_id in match_ids(split):
        evs = events(match_id)
        found_here = detect(evs, freeze_frames(match_id), **options) if pattern in NEEDS_FRAMES else detect(evs, **options)
        f = {(match_id, key) for key in found_here}
        t = {(match_id, key) for key in flags(evs)}
        found |= f
        truth |= t
        per_match.append({"match_id": match_id, **score(f, t)})
    return {"pattern": pattern, "split": split, "matches": len(per_match), "options": options,
            **score(found, truth), "per_match": per_match, "found_keys": found, "truth_keys": truth}


def results_file(pattern, split):
    return RESULTS / f"{pattern}.{split}.json"


def save(result):
    RESULTS.mkdir(exist_ok=True)
    keep = {k: v for k, v in result.items() if not k.endswith("_keys")}
    keep["run_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path = results_file(result["pattern"], result["split"])
    path.write_text(json.dumps(keep, indent=2) + "\n")
    return path


def record(result):
    """Write a held-out result into the entry and mark its query executed."""
    path = CORPUS / "entries" / f"{result['pattern']}.json"
    entry = json.loads(path.read_text())
    evidence = entry["evidence"]
    evidence["results"] = [r for r in evidence.get("results", []) if r["split"] != result["split"]]
    evidence["results"].append({
        "split": result["split"],
        "matches": result["matches"],
        "precision": result["precision"],
        "recall": result["recall"],
        "f1": result["f1"],
        "results_file": str(results_file(result["pattern"], result["split"]).relative_to(ROOT)),
    })
    entry["query"]["status"] = "executed"
    entry["query"]["evaluator"] = "tactibench/detectors.py (handwritten reference rule, not a PitchQL compiler)"
    path.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
