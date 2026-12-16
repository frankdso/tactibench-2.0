"""The validation report: what the validator enforces and found, how well each entry's text, sketch and
query line up, and where each kind of evaluation stands. Same section shape as the benchmark card, so the
app shows both the same way. Written to results/validation_report.json; validate fails if it's stale."""

import json
import re

from .corpus import ROOT, check
from .coverage import build as build_coverage

OUT = ROOT / "results" / "validation_report.json"

RULES = [
    "Every entry and source has to match the schema, or it doesn't load at all.",
    "Links have to point somewhere real: citations to a source we have, links to an entry we have, and a rivalry "
    "listed on both entries.",
    "Every threshold needs a unit that makes sense for the pitch it's measured on, a sensible value, and has to "
    "actually be used by the query.",
    "Each entry needs at least three phrasings, in at least two styles, with no repeats. Quoted ones have to say "
    "where they're from.",
    "The sketch can only have one ball, arrows have to start at their player, and every player marked as a role has "
    "to be a role the definition names.",
    "A query we run has to say what runs it. One we haven't settled has to list what's still open.",
    "A Tier A entry has to say which StatsBomb flag it's checked against, and its query can't peek at that flag. "
    "Tier B needs a dataset. Tier C has to name its rivals.",
    "Nothing gets marked reviewed without two reviewers and every phrasing we wrote checked as meaning the same thing. "
    "Nothing gets frozen while its query syntax is still open.",
    "The generated pages (coverage, card, this report, the clips and the hard set) have to be up to date.",
]

UNIT_WORDS = {"seconds": "s", "metres": " m", "m_per_s": " m/s", "sb_units": " units", "degrees": "°",
              "count": "", "fraction": ""}


def number(t):
    return f"{t.value:g}{UNIT_WORDS.get(t.unit, '')}"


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
    if unit == "count" and value == 0:
        out |= {"no", "none", "nobody", "without", "anyone else", "before any"}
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
        "unstated": [number(t) for t in thresholds if t.name not in said],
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
            gaps.append([entries[pid].title, "The sketch doesn't show the "
                         + " or ".join(x.replace("_", " ") for x in r["missing_roles"]) + "."])
        if r["unstated"]:
            gaps.append([entries[pid].title, "No phrasing writes " + " or ".join(r["unstated"])
                         + ". Probably said another way, but worth checking."])

    def titled(ids):
        return " and ".join(entries[i].title if i in entries else i for i in ids.split(", ")) if ids else "–"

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
    n = len(entries)
    frozen = t["review_status"].get("frozen", 0)
    labelled = review and review.get("raters")

    def pct(x):
        return f"{x * 100:.0f}%"

    sections = [
        section("summary", "Where things stand", facts=[
            ["Checker", "Nothing wrong: no errors or warnings across all "
                        f"{n} entries and {len(report.sources)} sources." if not report.warnings and not report.errors
                        else f"{len(report.errors)} errors and {len(report.warnings)} warnings."],
            ["Frozen", "None yet. Everything is still a draft." if not frozen else f"{frozen} of {n}."],
            ["Sketches", f"{full_sketch} of {n} show every role the definition talks about."],
            ["Phrasings", f"{all_said} of {n} write out every number in the definition somewhere. "
                          f"{t['phrasings_audited']} of {t['phrasings']} have been checked by one of us."],
            ["Tier A", f"{len(tier_a)} entries checked against StatsBomb on matches we never tuned on. Precision "
                       f"runs from {pct(min(s['precision'] for s in held))} to {pct(max(s['precision'] for s in held))}, "
                       f"recall from {pct(min(s['recall'] for s in held))} to {pct(max(s['recall'] for s in held))}."],
            ["Tier B clips", "Nobody has labelled any yet." if not labelled else
                             f"Labelled by {len(review['raters'])} of us, agreement (kappa) {review.get('kappa')}."],
            ["Tier C", f"{len(pairs)} pairs of rival definitions compared. Agreement (kappa) runs from "
                       f"{min(kappas):.2f} to {max(kappas):.2f}."],
            ["Hard set", "Not drawn yet." if not hard else
                         f"{hard['ruled']} of {hard['cases']} moments ruled on so far."],
        ]),
        section("rules", "What the checker won't let through", lists=[{"title": None, "items": RULES}],
                paragraphs=None if not report.warnings else ["Current warnings: " + "; ".join(report.warnings)]),
        section("consistency", "Do the text and the sketch agree?",
                paragraphs=[
                    "The checker already makes sure every number is used by the query and every marked player is a "
                    "real role. This goes the other way: does the sketch show every role, and does at least one "
                    "phrasing write out each number?",
                    "The second one is just a text search, so it misses things like 'half a second'. Treat it as a "
                    "pointer for the phrasing check, not a replacement for it.",
                ],
                table={"columns": ["Entry", "Roles drawn", "Numbers written out", "Phrasings checked"],
                       "rows": [[entries[pid].title, f"{r['roles_in_sketch']} of {r['roles']}",
                                 f"{r['thresholds_in_phrasings']} of {r['thresholds']}" if r["thresholds"] else "–",
                                 f"{r['audited']} of {r['phrasings']}"] for pid, r in rows.items()]}),
        section("gaps", "Worth a second look",
                table={"columns": ["Entry", "What"], "rows": gaps} if gaps else None,
                paragraphs=None if gaps else ["Nothing: every sketch shows every role and every number is written out."]),
        section("tier_b_review", "Clip labels",
                table={"columns": ["Entry", "Clips", "Yes", "No", "Not decided", "Precision", "Kappa"],
                       "rows": review_rows} if review_rows else None,
                paragraphs=["A clip only counts as yes or no once two of us have given the same answer. Anything "
                            "else stays undecided. Precision is the share of decided clips that were a yes."]),
    ]
    if hard:
        sections.append(section("hard_set", "Hard set", paragraphs=[
            f"{hard['cases']} moments where two definitions of the same thing disagree, "
            f"{hard['cases'] // max(len(hard['groups']), 1)} for each idea. We each say whether it's the real thing "
            "before seeing which definition said what."],
            table={"columns": ["Idea", "Moments", "Ruled on", "Said 'depends'", "Closest to what we said"],
                   "rows": [[g.replace("_", " ").capitalize(), r["cases"], r["ruled"], r["boundary"],
                             titled(r["favoured"])] for g, r in hard["groups"].items()]}))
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
