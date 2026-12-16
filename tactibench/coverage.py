"""The coverage matrix: for every entry, where its definition comes from, what data can represent it,
what it has actually been run on and what evidence that produced. Written to results/coverage.json
and results/coverage.csv; validate fails if they fall behind the entries."""

import csv
import io
import json
from collections import Counter

from .corpus import ROOT, check

OUT = ROOT / "results"
JSON_FILE = OUT / "coverage.json"
CSV_FILE = OUT / "coverage.csv"

COLUMNS = [
    ("pattern_id", "entry id"),
    ("title", "title"),
    ("family", "pattern family"),
    ("conflict_group", "entries that read the same idea differently share a group (smallest id in it)"),
    ("tier", "A provider flag to score against, B our rule with counts or review clips, C competing readings compared"),
    ("availability", "what the entry says can represent it: provider_labels, events, tracking or none"),
    ("source_kinds", "kinds of source the definition cites"),
    ("sources", "sources the definition cites"),
    ("provider_definition", "the definition cites a provider's own spec"),
    ("own_thresholds", "uses thresholds we chose (tactibench_operational)"),
    ("primitives", "raw data the query reads: event, tracking"),
    ("needs_360", "needs StatsBomb 360 freeze frames"),
    ("datasets", "datasets named in the evidence"),
    ("provider_flag", "the provider flag a Tier A rule is scored against"),
    ("query_status", "executed, specification_reviewed or unresolved_syntax"),
    ("evaluator", "which handwritten evaluator runs it, if any"),
    ("evaluated_on", "splits or matches it has been run on"),
    ("evidence", "what that run produced"),
    ("held_out", "Tier A precision / recall on held-out splits"),
    ("hits", "Tier B event hits on dev"),
    ("review_clips", "Tier B tracking clips sampled for human review (hits + near-misses)"),
    ("raters", "people who have labelled its clips"),
    ("overlaps_with", "rival readings it is compared with (Tier C)"),
    ("phrasings", "phrasings"),
    ("phrasings_cited", "phrasings quoted from a source"),
    ("phrasings_audited", "phrasings checked for same meaning"),
    ("review_status", "draft, in_review, reviewed or frozen"),
    ("gap", "what stops it being run, for entries that haven't been"),
]

SPLIT_NAMES = {"dev": "WC 2022 group stage", "test": "WC 2022 knockouts", "euro2020": "Euro 2020"}


def evaluator_kind(path):
    if not path:
        return None
    return path.split(" ")[0].removeprefix("tactibench/").removesuffix(".py")


def groups(entries):
    """Connected components of conflicts_with, named by their smallest id."""
    seen, out = set(), {}
    for pid in sorted(entries):
        if pid in seen or not entries[pid].conflicts_with:
            continue
        todo, members = [pid], set()
        while todo:
            p = todo.pop()
            if p in members:
                continue
            members.add(p)
            todo += [o for o in entries[p].conflicts_with if o in entries]
        seen |= members
        for m in members:
            out[m] = min(members)
    return out


def row(e, sources, group):
    ev, q = e.evidence, e.query
    cited = sorted({c.source_id for c in e.definition.citations})
    steps = q.logic.steps
    evaluated, evidence = [], []

    if ev.results:
        evaluated += [f"{r.split} ({r.matches} matches)" for r in ev.results]
        evidence.append("held-out scores")
    if ev.hits:
        evaluated.append(f"{ev.hits.split} ({ev.hits.matches} matches)")
        evidence.append("hit counts")
    if ev.verification:
        v = ev.verification
        evaluated.append(f"{v.dataset} review matches ({v.matches})")
        evidence.append("review clips, labelled" if v.raters else "review clips, unlabelled")
    if ev.overlaps:
        o = ev.overlaps[0]
        evaluated.append(f"{o.split} ({o.matches} matches)")
        evidence.append("overlap with rivals")

    return {
        "pattern_id": e.pattern_id,
        "title": e.title,
        "family": e.family,
        "conflict_group": group,
        "tier": ev.tier,
        "availability": ev.availability,
        "source_kinds": sorted({sources[s].kind for s in cited if s in sources}),
        "sources": cited,
        "provider_definition": any(sources[s].kind == "provider_spec" for s in cited if s in sources),
        "own_thresholds": "tactibench_operational" in cited,
        "primitives": sorted({s.source for s in steps} - {"derived"}),
        "needs_360": any(s.match.get("kind") == "freeze_frame_players" for s in steps),
        "datasets": ev.datasets,
        "provider_flag": ev.provider_flag,
        "query_status": q.status,
        "evaluator": evaluator_kind(q.evaluator),
        "evaluated_on": sorted(set(evaluated)),
        "evidence": evidence or ["none"],
        "held_out": {r.split: {"precision": r.precision, "recall": r.recall} for r in ev.results} or None,
        "hits": ev.hits.count if ev.hits else None,
        "review_clips": ev.verification.hits_sampled + ev.verification.near_misses_sampled if ev.verification else None,
        "raters": len(ev.verification.raters) if ev.verification else None,
        "overlaps_with": sorted({o.other for o in ev.overlaps}),
        "phrasings": len(e.phrasings),
        "phrasings_cited": sum(p.origin == "cited" for p in e.phrasings),
        "phrasings_audited": sum(p.audit is not None for p in e.phrasings),
        "review_status": e.review.status,
        "gap": q.open_questions[0] if q.status != "executed" and q.open_questions else None,
    }


def count(rows, key):
    c = Counter()
    for r in rows:
        values = r[key] if isinstance(r[key], list) else [r[key]]
        c.update("none" if v is None else str(v).lower() if isinstance(v, bool) else str(v) for v in values)
    return dict(sorted(c.items()))


def crosstab(rows, a, b):
    out = {}
    for r in rows:
        out.setdefault(r[a], Counter())[r[b]] += 1
    return {k: dict(sorted(v.items())) for k, v in sorted(out.items())}


def build(report=None):
    report = report or check()
    if report.errors:
        raise SystemExit("fix the validate errors first")
    entries = report.entries
    group_of = groups(entries)
    rows = [row(entries[p], report.sources, group_of.get(p)) for p in sorted(entries)]

    totals = {
        "entries": len(rows),
        "tier_by_availability": crosstab(rows, "tier", "availability"),
        "family_by_tier": crosstab(rows, "family", "tier"),
        "query_status": count(rows, "query_status"),
        "evaluator": count(rows, "evaluator"),
        "primitives": count(rows, "primitives"),
        "needs_360": count(rows, "needs_360"),
        "source_kinds": count(rows, "source_kinds"),
        "provider_definition": count(rows, "provider_definition"),
        "own_thresholds": count(rows, "own_thresholds"),
        "evidence": count(rows, "evidence"),
        "conflict_groups": len({r["conflict_group"] for r in rows if r["conflict_group"]}),
        "in_a_conflict_group": sum(r["conflict_group"] is not None for r in rows),
        "review_status": count(rows, "review_status"),
        "phrasings": sum(r["phrasings"] for r in rows),
        "phrasings_cited": sum(r["phrasings_cited"] for r in rows),
        "phrasings_audited": sum(r["phrasings_audited"] for r in rows),
        "review_clips": sum(r["review_clips"] or 0 for r in rows),
    }
    return {
        "splits": SPLIT_NAMES,
        "columns": dict(COLUMNS),
        "totals": totals,
        "rows": rows,
    }


def to_csv(matrix):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    names = [name for name, _ in COLUMNS]
    w.writerow(names)
    for r in matrix["rows"]:
        out = []
        for name in names:
            v = r[name]
            if name == "held_out" and v:
                v = "; ".join(f"{s} P {x['precision']} R {x['recall']}" for s, x in v.items())
            elif isinstance(v, list):
                v = "; ".join(v)
            elif isinstance(v, bool):
                v = "yes" if v else "no"
            out.append("" if v is None else v)
        w.writerow(out)
    return buf.getvalue()


def render(matrix):
    return json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", to_csv(matrix)


def save(report=None):
    as_json, as_csv = render(build(report))
    JSON_FILE.write_text(as_json)
    CSV_FILE.write_text(as_csv)
    return json.loads(as_json)


def stale(report=None):
    """True when the files on disk don't match what the entries say now."""
    if not JSON_FILE.exists() or not CSV_FILE.exists():
        return True
    as_json, as_csv = render(build(report))
    return JSON_FILE.read_text() != as_json or CSV_FILE.read_text() != as_csv
