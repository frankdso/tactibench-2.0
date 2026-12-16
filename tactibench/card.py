"""The benchmark card: what TactiBench is, what's in it, what it was checked against and what it can't
tell you. The words are written here; every number is taken from the corpus and the results files, so
the card can't drift from them. Written to results/benchmark_card.json; validate fails if it's stale."""

import json
from collections import Counter

from .corpus import ROOT, check
from .coverage import build as build_coverage

OUT = ROOT / "results" / "benchmark_card.json"
RESULTS = ROOT / "results"

AUTHORS = ["Khush Golani", "Francis D Souza"]
REPOSITORY = "https://github.com/frankdso/tactibench-2.0"

FAMILY_NAMES = {
    "pressing": "pressing",
    "transition": "transitions",
    "passing_combination": "passing combinations",
    "spatial_run": "spatial runs",
    "other": "other",
}

PURPOSE = [
    "TactiBench is a corpus of football tactical patterns. Each pattern is written four ways: as a precise "
    "definition tied to its source, as several plain-language phrasings, as a sketch on a pitch and as a reference "
    "query. The question it is built to help answer is whether a tactical request keeps the same meaning across "
    "those four forms, and how far each one can be checked against real match data.",
    "Where two sources use the same word for different things (Opta's cross and Wyscout's cross, say), both are "
    "kept as separate entries and linked, rather than merged into one answer.",
]

USERS = [
    "People building a tactical query language or a text-to-query assistant, who need requests with a known "
    "meaning and a reference answer to test against.",
    "People comparing provider definitions, who want the differences written down with thresholds and counted "
    "on the same matches.",
]

NOT_FOR = [
    "Judging players, teams or coaches. The rules find patterns; they say nothing about whether a pattern was a "
    "good idea.",
    "Ranking data providers. Tier A checks our rules against StatsBomb's own flags, so it measures how well we "
    "follow StatsBomb's specification, not how accurate StatsBomb is.",
    "Estimating how often a pattern happens in football. Counts come from 48 group-stage World Cup matches and "
    "7 German matches, and reviewed samples don't estimate recall.",
    "Real-time use. Nothing here has been timed or built for live data.",
]

ENTRY_FIELDS = [
    ["Definition", "the operational definition, its citations, participant roles, thresholds with units, time "
                   "window and coordinate convention"],
    ["Phrasings", "at least three plain-language versions in at least two registers (coaching, broadcast, analyst, "
                  "provider spec, academic); cited ones carry the source"],
    ["Sketch", "players, ball, runs, passes and zones on a normalised pitch, exportable as SVG"],
    ["Query", "reference PitchQL plus the same logic as structured steps and conditions, with its status and, "
              "if it runs, which evaluator runs it"],
    ["Evidence", "the tier, the data it can run on and every result recorded against it"],
    ["Review", "draft, in review, reviewed or frozen, and who reviewed it"],
    ["Links", "entries that conflict with it or are related; linked entries stay on one side of any split"],
]

LIMITATIONS = [
    "No entry is frozen. All {entries} are drafts, so the definitions and reference answers can still change.",
    "There is no PitchQL compiler. The reference queries are text plus structured logic; the {runs} that run do "
    "so through handwritten Python evaluators, which are supporting tools, not a compiler.",
    "Tier A shares a provider with its labels: rules read StatsBomb events and are scored against StatsBomb flags. "
    "That measures conformance to StatsBomb's specification, not independent recognition of what happened.",
    "No human has labelled a review clip yet ({clips} are waiting), so Tier B tracking rules have counts but no "
    "measured precision. A clip only counts once two raters have answered yes or no.",
    "No phrasing has been audited for same meaning ({phrasings} phrasings, {cited} quoted from a source).",
    "{own} entries use thresholds we chose ourselves (tactibench_operational). They are written down, not "
    "validated.",
    "The three IDSSE review matches are a chosen subset, not a held-out split: no tuning log was kept and five of "
    "the seven IDSSE matches involve Fortuna Düsseldorf.",
    "StatsBomb 360 frames only show players in the broadcast picture, which caps what the through-ball "
    "readings can see.",
    "Tier C readings of Opta and Wyscout definitions run on StatsBomb events, so they are our approximations of "
    "those definitions, not those providers' own labels.",
    "Several rules carry smaller known gaps (for example overlaps follow the ball rather than a named carrier, and "
    "the tactical-foul rule doesn't check for stoppages). Each is written in that entry's notes.",
]

ETHICS = [
    "Our code is MIT licensed. Our entries, sources and results are CC BY 4.0: use and adapt them for anything, "
    "with credit. That covers only what we wrote and computed; quotes stay with their owners, and results "
    "computed from StatsBomb data are still bound by StatsBomb's non-commercial terms.",
    "Match data covers professional matches that were broadcast publicly. StatsBomb events name players; they are "
    "not redistributed here and are downloaded by each user under StatsBomb's terms.",
    "The review clips redistribute IDSSE positions only, with no player names or shirt numbers, and carry the "
    "dataset's CC BY 4.0 attribution and a statement of what we changed.",
    "Provider definitions are cited with short quotes and links; their full documents are not copied.",
]

REPRODUCE = [
    ["pip install -r requirements.txt", "Python dependencies"],
    ["python -m tactibench validate", "check every entry, source and generated file"],
    ["python -m tactibench run all --split dev", "score the Tier A rules on dev (downloads StatsBomb open data)"],
    ["python -m tactibench count", "Tier B event rule counts on dev"],
    ["python -m tactibench compare", "Tier C rival readings side by side on dev"],
    ["python -m tactibench agreement", "score the human review labels in results/tier_b/labels/"],
    ["python -m tactibench hardset", "draw the Tier C hard set once (seed 2026); reviewers rule on it in the app"],
    ["python -m tactibench review <id> reviewed --by A --by B", "mark an entry reviewed or frozen once its checks pass"],
    ["python -m tactibench reports", "rewrite the coverage matrix, this card and the validation report"],
    ["python -m tactibench release --version 0.1.0", "bundle corpus, schema and results with a checksum manifest"],
    ["python -m tactibench serve", "JSON API over entries, evidence, coverage, review records and this card"],
    ["pnpm install && pnpm dev", "the catalogue, sketch editor, coverage page and this card in a browser"],
]


def read(rel):
    return json.loads((ROOT / rel).read_text())


def pct(x):
    return None if x is None else round(x * 100, 1)


def section(id, title, **parts):
    return {"id": id, "title": title, **parts}


def tier_a_table(entries):
    rows = []
    for pid in sorted(p for p, e in entries.items() if e.evidence.tier == "A"):
        e = entries[pid]
        dev = read(f"results/{pid}.dev.json")
        by_split = {r.split: r for r in e.evidence.results}
        row = [e.title, e.evidence.provider_flag, f"{pct(dev['precision'])} / {pct(dev['recall'])}"]
        for split in ("test", "euro2020"):
            r = by_split.get(split)
            row.append(f"{pct(r.precision)} / {pct(r.recall)}" if r else "not run")
        rows.append(row)
    return {"columns": ["Entry", "StatsBomb flag", "Dev P / R %", "Test P / R %", "Euro 2020 P / R %"], "rows": rows}


def tier_b_events(entries):
    data = read("results/events/dev.json")
    rows = [[entries[p].title, f"{row['hits']:,}", row["per_match"], row["unit"]]
            for p, row in sorted(data["patterns"].items(), key=lambda kv: -kv[1]["hits"]) if p in entries]
    return {"columns": ["Entry", "Hits on dev", "Per match", "Counted per"], "rows": rows}


def tier_b_tracking(entries):
    sample = read("results/tier_b/sample.json")
    rows = [[entries[p].title if p in entries else p, c["hits"], c["near_misses"],
             sum(w["pattern"] == p and w["kind"] == "hit" for w in sample["windows"]),
             sum(w["pattern"] == p and w["kind"] == "near_miss" for w in sample["windows"])]
            for p, c in sorted(sample["counts"].items())]
    return sample, {"columns": ["Entry", "Hits found", "Near-misses found", "Hits sampled", "Near-misses sampled"],
                    "rows": rows}


def hard_set_note():
    from .hardset import RULINGS, SET_FILE, score

    if not SET_FILE.exists():
        return None
    h = score(RULINGS)
    return [f"Hard set {h['set']}: {h['cases']} moments where the readings disagree, {h['cases'] // len(h['groups'])} "
            f"per idea, drawn once with seed {h['seed']}. A reviewer says whether each is an instance of the idea "
            "before seeing what each reading said; 'depends' marks a boundary case. "
            + (f"Ruled on so far: {h['ruled']} of {h['cases']}." if h["ruled"] else "None ruled on yet.")]


def tier_c_table():
    data = read("results/contested/dev.json")
    rows = []
    for group, g in data["groups"].items():
        for pair in g["pairs"]:
            rows.append([group.replace("_", " "), f"{pair['first']} / {pair['second']}",
                         f"{g['counts'][pair['first']]:,} / {g['counts'][pair['second']]:,}", f"{pair['both']:,}",
                         pair["jaccard"], pair["kappa"]])
    return {"columns": ["Idea", "Readings", "Each finds", "Both", "Jaccard", "Kappa"], "rows": rows}


def build(report=None):
    report = report or check()
    if report.errors:
        raise SystemExit("fix the validate errors first")
    entries, sources = report.entries, report.sources
    cov = build_coverage(report)
    t, rows = cov["totals"], cov["rows"]

    tactics = len({r["conflict_group"] or r["pattern_id"] for r in rows})
    families = Counter(e.family for e in entries.values())
    registers = Counter(p.source_register for e in entries.values() for p in e.phrasings)
    tiers = Counter(e.evidence.tier for e in entries.values())
    source_kinds = Counter(s.kind for s in sources.values())
    versions = sorted({e.query.pitchql_version for e in entries.values()})
    schema = sorted({e.schema_version for e in entries.values()})
    sample, tracking_table = tier_b_tracking(entries)
    events = read("results/events/dev.json")
    contested = read("results/contested/dev.json")
    dev_matches = read(f"results/{next(p for p, e in entries.items() if e.evidence.tier == 'A')}.dev.json")["matches"]
    split_matches = {r.split: r.matches for e in entries.values() for r in e.evidence.results}

    numbers = {
        "entries": len(entries), "runs": t["query_status"].get("executed", 0), "clips": t["review_clips"],
        "phrasings": t["phrasings"], "cited": t["phrasings_cited"], "own": t["own_thresholds"].get("true", 0),
    }

    card = {
        "name": "TactiBench",
        "summary": f"{len(entries)} entries covering {tactics} football tactical patterns, each with a sourced "
                   f"definition, phrasings, a pitch sketch and a reference query, checked against match data "
                   f"where data allows.",
        "authors": AUTHORS,
        "made_for": "COMP 4900 final project (P3-c), Carleton University, 2026",
        "repository": REPOSITORY,
        "status": "draft" if not any(e.review.status == "frozen" for e in entries.values()) else "partly frozen",
        "sections": [
            section("glance", "At a glance", facts=[
                ["Entries", f"{len(entries)} ({tactics} distinct tactics; {t['in_a_conflict_group']} entries sit in "
                            f"{t['conflict_groups']} groups of rival definitions)"],
                ["Families", ", ".join(f"{FAMILY_NAMES[f]} {n}" for f, n in sorted(families.items()))],
                ["Evidence tiers", f"A {tiers['A']}, B {tiers['B']}, C {tiers['C']}"],
                ["Queries", f"{numbers['runs']} run through a handwritten evaluator, "
                            f"{t['query_status'].get('unresolved_syntax', 0)} specification only"],
                ["Phrasings", f"{t['phrasings']}, {t['phrasings_cited']} quoted from a source, "
                              f"{t['phrasings_audited']} audited"],
                ["Sources", f"{len(sources)} ("
                            + ", ".join(f"{k.replace('_', ' ')} {n}" for k, n in sorted(source_kinds.items())) + ")"],
                ["Versions", f"entry schema {', '.join(schema)}; PitchQL {', '.join(versions)}; "
                             f"StatsBomb open data 1.1.0"],
                ["Status", "every entry is a draft; nothing is frozen yet"],
                ["Licence", "code MIT (LICENSE); corpus and results CC BY 4.0 (corpus/LICENSE); data keeps its own "
                            "licences (below)"],
            ]),
            section("purpose", "What it's for", paragraphs=PURPOSE, lists=[
                {"title": "Meant for", "items": USERS},
                {"title": "Not meant for", "items": NOT_FOR},
            ]),
            section("entry", "What an entry holds", table={"columns": ["Part", "What it holds"], "rows": ENTRY_FIELDS},
                    paragraphs=[f"Phrasings by register: "
                                + ", ".join(f"{k.replace('_', ' ')} {n}" for k, n in sorted(registers.items())) + "."]),
            section("data", "Data", table={
                "columns": ["Dataset", "Used for", "Matches", "Licence", "In this repository"],
                "rows": [
                    ["StatsBomb open data, FIFA World Cup 2022", "Tier A, Tier B event rules, Tier C",
                     dev_matches + split_matches.get("test", 0), "attribution, non-commercial", "no; downloaded on first run"],
                    ["StatsBomb open data, UEFA Euro 2020", "Tier A second held-out set",
                     split_matches.get("euro2020", 0), "attribution, non-commercial", "no; downloaded on first run"],
                    ["StatsBomb 360 frames (same competitions)", "through-ball readings", "as above",
                     "attribution, non-commercial", "no"],
                    ["IDSSE (Bassek et al. 2025)", "Tier B tracking rules and review clips", 7, "CC BY 4.0",
                     "raw files no; short changed clips yes, with attribution"],
                    ["Opta, Wyscout, FIFA definitions", "wording of Tier C entries", "–",
                     "cited and quoted briefly", "links only"],
                ]}),
            section("splits", "Splits", table={
                "columns": ["Split", "Matches", "Used for"],
                "rows": [
                    ["dev: World Cup 2022 group stage", dev_matches, "writing and tuning every rule; all Tier B and C counts"],
                    ["test: World Cup 2022 knockouts", split_matches.get("test", 0), "Tier A, run once per rule after it was frozen"],
                    ["euro2020: Euro 2020", split_matches.get("euro2020", 0), "Tier A, run once, a different tournament"],
                    ["IDSSE review subset", len(sample["review_matches"]),
                     f"Tier B review clips ({', '.join(sample['review_matches'])}); a chosen subset, not held out"],
                ]},
                paragraphs=["Splits above are by match. Anyone splitting the entries themselves (to train and test a "
                            "text-to-query system, say) should keep linked entries together, so a system isn't "
                            "tested on the twin of a reading it trained on; the catalogue shows each group."]),
            section("tiers", "How each tier is checked", lists=[{"title": None, "items": [
                f"Tier A ({tiers['A']} entries): our rule rebuilds a StatsBomb flag from raw events without reading "
                "the flag, and is scored with precision and recall against it. Held-out splits were run once.",
                f"Tier B ({tiers['B']} entries): no provider labels the pattern. Event rules are counted on dev "
                f"({len(events['patterns'])} rules, {events['matches']} matches). Tracking rules are sampled into "
                f"{t['review_clips']} review clips (seed {sample['seed']}: up to 5 hits and 2 near-misses per rule) "
                "for two raters to label yes, no or unsure with the definition shown and the rule's decision hidden. "
                "Precision counts a clip only once two raters have decided it; agreement is Cohen's kappa.",
                f"Tier C ({tiers['C']} entries): rival readings of one idea run on the same "
                f"{contested['matches']} matches and are compared by overlap (Jaccard) and agreement (kappa) on a "
                "shared pool. Nothing is scored as right or wrong.",
            ]}]),
            section("tier_a", "Tier A results", table=tier_a_table(entries), paragraphs=[
                "P is precision, R is recall, both against StatsBomb's own flag. Through-ball precision is low "
                "because the rule finds far more passes than StatsBomb flags; that entry's notes give the numbers."]),
            section("tier_b_events", "Tier B event rule counts (dev)", table=tier_b_events(entries)),
            section("tier_b_tracking", "Tier B review sample", table=tracking_table, paragraphs=[
                f"Sample {sample['sample']}. Labelled so far: 0 of {t['review_clips']} clips."
                if not any(r["raters"] for r in rows) else
                f"Sample {sample['sample']}. See results/tier_b/report.json for the scored labels."]),
            section("tier_c", "Tier C overlaps (dev)", table=tier_c_table(), paragraphs=hard_set_note()),
            section("limits", "What it can't tell you", lists=[{"title": None, "items": [
                line.format(**numbers) for line in LIMITATIONS]}]),
            section("ethics", "Licences and people in the data", lists=[{"title": None, "items": ETHICS}]),
            section("reproduce", "Reproduce it", table={"columns": ["Command", "What it does"], "rows": REPRODUCE}),
            section("cite", "Cite", paragraphs=[
                f"{' and '.join(AUTHORS)}. TactiBench: a visual and reproducible benchmark of soccer tactical "
                f"queries. COMP 4900 project, Carleton University, 2026. {REPOSITORY}",
                "If you use the review clips, also cite Bassek, Rein, Weber and Memmert (2025), An integrated "
                "dataset of spatiotemporal and event data in elite soccer, Scientific Data 12:195, "
                "https://doi.org/10.1038/s41597-025-04505-y.",
            ]),
        ],
    }
    return card


def render(card):
    return json.dumps(card, indent=2, ensure_ascii=False) + "\n"


def save(report=None):
    text = render(build(report))
    OUT.write_text(text)
    return json.loads(text)


def stale(report=None):
    return not OUT.exists() or OUT.read_text() != render(build(report))
