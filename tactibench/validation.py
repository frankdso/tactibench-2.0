"""The validation report: what the validator enforces and found, how well each entry's text, sketch and
query line up, and where each kind of evaluation stands. Same section shape as the benchmark card, so the
app shows both the same way. Written to results/validation_report.json; validate fails if it's stale."""

import json
import re

from .corpus import ROOT, check
from .coverage import build as build_coverage

OUT = ROOT / "results" / "validation_report.json"

RULES = [
    "Every entry and source parses and matches the schema (schema/entry.schema.json).",
    "File names match ids; every citation names a known source; every link names a known entry; conflicts are "
    "listed on both sides; datasets are known.",
    "Thresholds carry a unit that fits the coordinate system and a value in range; every threshold is used in a "
    "query condition.",
    "At least three phrasings in at least two registers, none repeated; cited phrasings carry their citation and "
    "only those do.",
    "Sketch ids are unique, there is at most one ball, arrows start at the marker they belong to, and markers link "
    "only to roles the definition names.",
    "An executed query names its evaluator; an unresolved one lists its open questions.",
    "Tier A names the provider flag and its competitions, and its query never reads that flag. Tier B names a "
    "dataset. Tier C lists the entries it conflicts with.",
    "Reviewed or frozen entries need reviewers and every written phrasing audited as same meaning; frozen entries "
    "can't have unresolved query syntax.",
    "The labelling page shows the current definitions; the coverage matrix, benchmark card, this report and the "
    "hard set are current.",
]

NUMBER_WORDS = {
    1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
    11: "eleven", 12: "twelve", 15: "fifteen", 20: "twenty", 30: "thirty", 40: "forty", 50: "fifty",
}


FRACTION_WORDS = {0.25: ["quarter"], 0.5: ["half"], 0.75: ["three-quarters", "three quarters"],
                  1 / 3: ["third"], 2 / 3: ["two-thirds", "two thirds"]}
# StatsBomb x lines that phrasings name as parts of the pitch
PITCH_WORDS = {40: ["own third", "defensive third", "our third", "their third"], 60: ["halfway", "own half", "their half"],
               80: ["final third", "attacking third", "last third"]}


def spellings(value, unit):
    """Ways a threshold value might be written in a phrasing."""
    out = set()
    if float(value).is_integer():
        n = int(value)
        out |= {str(n)}
        if n in NUMBER_WORDS:
            out.add(NUMBER_WORDS[n])
    else:
        out |= {f"{value:g}", f"{value:g}".lstrip("0")}
    if unit == "fraction":
        # a share can be stated either way round: "a quarter closer" or "at most three-quarters as far"
        for v in (value, 1 - value):
            out |= {f"{v * 100:g}%", f"{v * 100:g} per cent"}
            out |= {w for f, words in FRACTION_WORDS.items() if abs(f - v) < 1e-6 for w in words}
    if unit == "sb_units" and value in PITCH_WORDS:
        out |= set(PITCH_WORDS[value])
    return out


def stated(threshold, text):
    words = text.lower()
    return any(re.search(rf"(?<![\w.]){re.escape(s)}(?!\w|\.\d)", words) for s in spellings(threshold.value, threshold.unit))


def consistency(entry):
    roles = [p.name for p in entry.definition.participants]
    in_sketch = {m.participant for m in entry.sketch.markers if m.participant}
    thresholds = entry.definition.thresholds
    said = [t.name for t in thresholds if any(stated(t, p.text) for p in entry.phrasings)]
    return {
        "roles": len(roles),
        "roles_in_sketch": sum(r in in_sketch for r in roles),
        "missing_roles": [r for r in roles if r not in in_sketch],
        "thresholds": len(thresholds),
        "thresholds_in_phrasings": len(said),
        "unstated": [t.name for t in thresholds if t.name not in said],
        "phrasings": len(entry.phrasings),
        "audited": sum(p.audit is not None for p in entry.phrasings),
        "same_meaning": sum(bool(p.audit and p.audit.same_meaning) for p in entry.phrasings),
    }


def section(id, title, **parts):
    return {"id": id, "title": title, **parts}


def review_state():
    from . import verify

    if not (verify.OUT / "sample.json").exists():
        return None
    try:
        return verify.score(save=False)
    except SystemExit as e:
        return {"error": str(e)}


def hard_set_state():
    from .hardset import RULINGS, SET_FILE, score

    if not SET_FILE.exists():
        return None
    return score(RULINGS)


def build(report=None):
    report = report or check()
    if report.errors:
        raise SystemExit("fix the validate errors first")
    entries = report.entries
    cov = build_coverage(report)
    t = cov["totals"]
    rows = {pid: consistency(entries[pid]) for pid in sorted(entries)}

    roles_total = sum(r["roles"] for r in rows.values())
    roles_drawn = sum(r["roles_in_sketch"] for r in rows.values())
    thr_total = sum(r["thresholds"] for r in rows.values())
    thr_said = sum(r["thresholds_in_phrasings"] for r in rows.values())
    full_sketch = sum(r["roles_in_sketch"] == r["roles"] for r in rows.values())
    all_said = sum(r["thresholds_in_phrasings"] == r["thresholds"] for r in rows.values())

    gaps = []
    for pid, r in rows.items():
        if r["missing_roles"]:
            gaps.append([entries[pid].title, "sketch", "no marker for " + ", ".join(r["missing_roles"])])
        if r["unstated"]:
            gaps.append([entries[pid].title, "phrasings", "no phrasing writes the value of " + ", ".join(r["unstated"])
                         + "; check it is said another way"])

    review = review_state()
    review_rows = []
    if review and "patterns" in review:
        for pattern, row in review["patterns"].items():
            hit = row["hit"]
            review_rows.append([entries[pattern].title if pattern in entries else pattern, hit["windows"],
                                hit["confirmed"], hit["rejected"], hit["unclear"],
                                "–" if row["precision"] is None else row["precision"],
                                "–" if row["kappa"] is None else row["kappa"]])

    hard = hard_set_state()
    tier_a = [r for r in cov["rows"] if r["held_out"]]
    held = [s for r in tier_a for s in r["held_out"].values()]
    pairs = [p for g in json.loads((ROOT / "results" / "contested" / "dev.json").read_text())["groups"].values()
             for p in g["pairs"]]
    kappas = [p["kappa"] for p in pairs if p["kappa"] is not None]

    sections = [
        section("summary", "Summary", facts=[
            ["Validator", f"{len(report.errors)} errors, {len(report.warnings)} warnings over {len(entries)} entries "
                          f"and {len(report.sources)} sources"],
            ["Complete entries", f"{len(entries)} of {len(entries)} have every required part (the schema refuses "
                                 f"anything less)"],
            ["Frozen", f"{t['review_status'].get('frozen', 0)} of {len(entries)}"],
            ["Sketch shows every role", f"{full_sketch} of {len(entries)} entries ({roles_drawn} of {roles_total} roles)"],
            ["Phrasings state every threshold", f"{all_said} of {len(entries)} entries ({thr_said} of {thr_total} "
                                                f"thresholds stated in at least one phrasing)"],
            ["Phrasings audited", f"{t['phrasings_audited']} of {t['phrasings']}"],
            ["Tier A", f"{len(tier_a)} entries scored on held-out splits; precision "
                       f"{min(s['precision'] for s in held):.3f}–{max(s['precision'] for s in held):.3f}, recall "
                       f"{min(s['recall'] for s in held):.3f}–{max(s['recall'] for s in held):.3f}"],
            ["Tier B review", "no labels yet" if not review or not review.get("raters") else
                              f"{len(review['raters'])} raters; overall kappa {review.get('kappa')}"],
            ["Tier C", f"{len(pairs)} pairs of rival readings; kappa {min(kappas):.3f}–{max(kappas):.3f}"],
            ["Hard set", "not drawn yet" if not hard else
                         f"{hard['cases']} cases, {hard['ruled']} ruled on by {len(hard['reviewers'])} "
                         + ("reviewer" if len(hard['reviewers']) == 1 else "reviewers")],
        ]),
        section("rules", "What the validator enforces", lists=[{"title": None, "items": RULES}],
                paragraphs=[f"Warnings now: {len(report.warnings)}." if not report.warnings else
                            "Warnings now: " + "; ".join(report.warnings)]),
        section("consistency", "Text, sketch and query",
                paragraphs=[
                    "The validator already guarantees that every threshold is used by the query and that sketch "
                    "markers only name real roles. These two checks go the other way and are reported, not enforced:",
                    "Roles in sketch: does every participant the definition names have a marker on the pitch? "
                    "Thresholds in phrasings: is each threshold's number written in at least one phrasing (as digits "
                    "or a word, or a percentage for fractions)? That second check is a text match, so it can miss a "
                    "rewording like 'half a second'; it points the phrasing audit at likely drift, it doesn't replace it.",
                ],
                table={"columns": ["Entry", "Roles in sketch", "Thresholds in phrasings", "Phrasings audited"],
                       "rows": [[entries[pid].title, f"{r['roles_in_sketch']} / {r['roles']}",
                                 f"{r['thresholds_in_phrasings']} / {r['thresholds']}",
                                 f"{r['audited']} / {r['phrasings']}"] for pid, r in rows.items()]}),
        section("gaps", "Worth a look in the audit",
                table={"columns": ["Entry", "Where", "What"], "rows": gaps} if gaps else None,
                paragraphs=None if gaps else ["None: every sketch shows every role and every threshold is stated."]),
        section("tier_b_review", "Tier B review labels",
                table={"columns": ["Entry", "Hits sampled", "Confirmed", "Rejected", "Unclear", "Precision", "Kappa"],
                       "rows": review_rows} if review_rows else None,
                paragraphs=["A hit is confirmed or rejected only once two raters have answered yes or no; anything "
                            "else is unclear. Precision is confirmed over decided hits; kappa is the mean over pairs "
                            "of raters on clips both decided."]),
    ]
    if hard:
        sections.append(section("hard_set", "Tier C hard set", paragraphs=[
            f"{hard['cases']} cases where rival readings disagree, drawn with seed {hard['seed']}. "
            f"{hard['ruled']} have at least one ruling."],
            table={"columns": ["Idea", "Cases", "Ruled on", "Boundary cases", "Readings judged right most often"],
                   "rows": [[g.replace("_", " "), r["cases"], r["ruled"], r["boundary"], r["favoured"] or "–"]
                            for g, r in hard["groups"].items()]}))
    for s in sections:
        for key in ("table", "paragraphs"):
            if s.get(key) is None:
                s.pop(key, None)
    return {"name": "TactiBench validation report", "sections": sections, "entries": rows}


def render(r):
    return json.dumps(r, indent=2, ensure_ascii=False) + "\n"


def save(report=None):
    text = render(build(report))
    OUT.write_text(text)
    return json.loads(text)


def stale(report=None):
    return not OUT.exists() or OUT.read_text() != render(build(report))
