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

REGISTERS = {"coaching": "coach", "broadcast": "commentator", "analyst": "analyst",
             "provider_spec": "the source's own words", "academic": "academic"}
SOURCE_KINDS = {"provider_spec": "provider", "academic": "academic", "coaching": "coaching", "internal": "ours",
                "analysis": "analysis"}

FAMILY_NAMES = {
    "pressing": "pressing",
    "transition": "transitions",
    "passing_combination": "passing combinations",
    "spatial_run": "spatial runs",
    "other": "other",
}

PURPOSE = [
    "TactiBench is a set of football tactics, each written down four ways: a precise definition with its source, a "
    "few plain-English phrasings, a sketch on a pitch, and a query. The point is to see whether a tactic still means "
    "the same thing in all four, and how much of it we can actually check against real matches.",
    "When two sources use the same word for different things (Opta's cross and Wyscout's cross, say), we keep both "
    "as separate entries and link them instead of picking a winner.",
]

USERS = [
    "Anyone building a tactics query language, or a tool that turns a sentence into a query, who needs requests "
    "with a known meaning and an answer to test against.",
    "Anyone comparing how data providers define things, who wants the differences written down with numbers and "
    "counted on the same matches.",
]

NOT_FOR = [
    "Judging players, teams or coaches. The rules find patterns; they don't say whether it was a good idea.",
    "Ranking data providers. Tier A checks our rules against StatsBomb's own labels, so it shows how closely we "
    "follow StatsBomb, not how accurate StatsBomb is.",
    "Saying how often something happens in football. The counts come from 48 World Cup group games and 7 German "
    "games, and the review samples can't tell you what the rules miss.",
    "Live use. None of it has been timed or built for live data.",
]

ENTRY_FIELDS = [
    ["Definition", "what counts, who's involved, the numbers (with units) and the time window, plus where it comes "
                   "from"],
    ["Phrasings", "at least three ways of saying it, in at least two styles (coach, commentator, analyst, the "
                  "source's own words). Quoted ones say who said them"],
    ["Sketch", "players, ball, runs, passes and zones on a pitch, which you can download as a picture"],
    ["Query", "the PitchQL query plus the same logic step by step, and whether we can run it yet"],
    ["Evidence", "which tier it's in, what data it runs on, and every result we've got for it"],
    ["Review", "draft, in review, reviewed or frozen, and who reviewed it"],
    ["Links", "rival definitions and related entries"],
]

LIMITATIONS = [
    "Nothing is frozen yet. All {entries} entries are drafts, so definitions and answers can still change.",
    "There's no PitchQL compiler. The {runs} queries that run go through Python we wrote by hand to follow each "
    "definition. That's a stand-in, not a compiler.",
    "Tier A reads StatsBomb's events and is scored against StatsBomb's labels, so it measures how closely we follow "
    "StatsBomb, not whether either of us is right about what happened.",
    "No human has labelled a review clip yet ({clips} are waiting), so the tracking rules have counts but no "
    "precision. A clip only counts once two of us agree on it.",
    "None of the {phrasings} phrasings has been checked for meaning the same as its definition yet ({cited} are "
    "quoted straight from a source).",
    "{own} entries use numbers we picked ourselves. They're written down, but nobody has tested whether they're the "
    "right numbers.",
    "The three IDSSE review games were picked by us, not held out. We didn't keep a log of tuning, and five of the "
    "seven IDSSE games involve Fortuna Düsseldorf.",
    "StatsBomb's 360 frames only show players who are on the TV picture, so the through-ball rules can't see "
    "anyone off screen.",
    "Our Opta and Wyscout versions run on StatsBomb events, so they're our reading of those definitions, not Opta's "
    "or Wyscout's own labels.",
    "Some rules have smaller known gaps (overlaps follow the ball rather than a named player, and the tactical-foul "
    "rule doesn't check for stoppages). Each one is written up in that entry's notes.",
]

ETHICS = [
    "Our code is MIT. Our entries, sources and results are CC BY 4.0, so anyone can use them for anything as long as "
    "they credit us. That only covers what we wrote and worked out: quotes still belong to whoever said them, and "
    "anything worked out from StatsBomb data still falls under StatsBomb's non-commercial terms.",
    "All the matches are professional games that were on TV. StatsBomb's data names players, so we don't include it; "
    "everyone downloads it themselves under StatsBomb's terms.",
    "The review clips only carry IDSSE player positions: no names, no shirt numbers. They credit the dataset (CC BY "
    "4.0) and say what we changed.",
    "Provider definitions are quoted briefly with a link. We don't copy their documents.",
]

REPRODUCE = [
    ["pip install -r requirements.txt", "install the Python side"],
    ["python -m tactibench validate", "check every entry, source and generated file"],
    ["python -m tactibench run all --split dev", "score the Tier A rules (downloads StatsBomb's data the first time)"],
    ["python -m tactibench count", "count the Tier B event rules"],
    ["python -m tactibench compare", "run the Tier C rival definitions side by side"],
    ["python -m tactibench agreement", "score the clip labels"],
    ["python -m tactibench hardset", "draw the hard set (only once)"],
    ["python -m tactibench review <entry> reviewed --by A --by B", "mark an entry reviewed or frozen"],
    ["python -m tactibench reports", "rewrite the coverage table, this card and the validation report"],
    ["python -m tactibench release --version 0.1.0", "bundle a release with checksums"],
    ["python -m tactibench serve", "start the API, which the app needs for saving"],
    ["pnpm install && pnpm dev", "open the app in a browser"],
]

SPLITS = {"dev": "Group stage", "test": "Knockouts", "euro2020": "Euro 2020"}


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
        row = [e.title, f"{pct(dev['precision'])} / {pct(dev['recall'])}"]
        for split in ("test", "euro2020"):
            r = by_split.get(split)
            row.append(f"{pct(r.precision)} / {pct(r.recall)}" if r else "not run")
        rows.append(row)
    return {"columns": ["Entry", "Group stage P / R %", "Knockouts P / R %", "Euro 2020 P / R %"], "rows": rows}


def tier_b_events(entries):
    data = read("results/events/dev.json")
    rows = [[entries[p].title, f"{row['hits']:,}", row["per_match"], row["unit"]]
            for p, row in sorted(data["patterns"].items(), key=lambda kv: -kv[1]["hits"]) if p in entries]
    return {"columns": ["Entry", "Found", "Per game", "Counted per"], "rows": rows}


def tier_b_tracking(entries):
    sample = read("results/tier_b/sample.json")
    rows = [[entries[p].title if p in entries else p, c["hits"], c["near_misses"],
             sum(w["pattern"] == p and w["kind"] == "hit" for w in sample["windows"]),
             sum(w["pattern"] == p and w["kind"] == "near_miss" for w in sample["windows"])]
            for p, c in sorted(sample["counts"].items())]
    return sample, {"columns": ["Entry", "Found", "Near misses", "Clips of hits", "Clips of near misses"],
                    "rows": rows}


def hard_set_note():
    from .hardset import RULINGS, SET_FILE, score

    if not SET_FILE.exists():
        return None
    h = score(RULINGS)
    return [f"We also picked {h['cases']} moments where two definitions disagree ({h['cases'] // len(h['groups'])} "
            "for each idea) for the hard set. Each of us says whether it's the real thing before seeing which "
            "definition said what, and 'depends' marks a genuine borderline case. "
            + (f"{h['ruled']} of {h['cases']} ruled on so far." if h["ruled"] else "None ruled on yet.")]


def tier_c_table(entries):
    data = read("results/contested/dev.json")
    rows = []

    def title(pid):
        base, _, rest = pid.partition(" (")
        if base not in entries:
            return pid
        return entries[base].title + (f", {rest.rstrip(')')}" if rest else "")

    for group, g in data["groups"].items():
        for pair in g["pairs"]:
            rows.append([title(pair["first"]), title(pair["second"]),
                         f"{g['counts'][pair['first']]:,} / {g['counts'][pair['second']]:,}", f"{pair['both']:,}",
                         pair["jaccard"], pair["kappa"]])
    return {"columns": ["One definition", "The other", "Each finds", "Both find", "Jaccard", "Kappa"], "rows": rows}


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
        "summary": f"{len(entries)} entries covering {tactics} football tactics. Each one has a definition with "
                   f"its source, a few ways of saying it, a sketch and a query, and we've checked them against real "
                   f"matches wherever the data lets us.",
        "authors": AUTHORS,
        "made_for": "COMP 4900 final project (P3-c), Carleton University, 2026",
        "repository": REPOSITORY,
        "status": "draft" if not any(e.review.status == "frozen" for e in entries.values()) else "partly frozen",
        "sections": [
            section("glance", "At a glance", facts=[
                ["Entries", f"{len(entries)} ({tactics} distinct tactics; {t['in_a_conflict_group']} of the entries "
                            f"are rival definitions of {t['conflict_groups']} ideas)"],
                ["Families", ", ".join(f"{FAMILY_NAMES[f]} {n}" for f, n in sorted(families.items()))],
                ["Tiers", f"A {tiers['A']}, B {tiers['B']}, C {tiers['C']}"],
                ["Queries", f"{numbers['runs']} run on our own code, "
                            f"{t['query_status'].get('unresolved_syntax', 0)} still have open syntax questions"],
                ["Phrasings", f"{t['phrasings']}, of which {t['phrasings_cited']} are quoted from a source; "
                              f"{t['phrasings_audited']} audited so far"],
                ["Sources", f"{len(sources)} ("
                            + ", ".join(f"{SOURCE_KINDS.get(k, k)} {n}" for k, n in sorted(source_kinds.items())) + ")"],
                ["Versions", f"entry format {', '.join(schema)}, PitchQL {', '.join(versions)}, StatsBomb open data "
                             "1.1.0"],
                ["Status", "everything is still a draft"],
                ["Licence", "code is MIT; entries and results are CC BY 4.0; the data keeps its own licences "
                            "(see below)"],
            ]),
            section("purpose", "What it's for", paragraphs=PURPOSE, lists=[
                {"title": "Useful for", "items": USERS},
                {"title": "Not for", "items": NOT_FOR},
            ]),
            section("entry", "What's in an entry", table={"columns": ["Part", "What's in it"], "rows": ENTRY_FIELDS},
                    paragraphs=["Phrasings by style: "
                                + ", ".join(f"{REGISTERS.get(k, k)} {n}" for k, n in sorted(registers.items()))
                                + "."]),
            section("data", "Data", table={
                "columns": ["Dataset", "What we use it for", "Games", "Licence", "In the repo?"],
                "rows": [
                    ["StatsBomb open data, World Cup 2022", "Tier A, Tier B event rules, Tier C",
                     dev_matches + split_matches.get("test", 0), "credit, non-commercial", "no, downloaded on first run"],
                    ["StatsBomb open data, Euro 2020", "a second Tier A test",
                     split_matches.get("euro2020", 0), "credit, non-commercial", "no, downloaded on first run"],
                    ["StatsBomb 360 frames (same games)", "the through-ball rules", "as above",
                     "credit, non-commercial", "no"],
                    ["IDSSE (Bassek et al. 2025)", "Tier B tracking rules and review clips", 7, "CC BY 4.0",
                     "only the short clips, with credit"],
                    ["Opta, Wyscout and FIFA definitions", "the wording of Tier C entries", "–",
                     "quoted briefly", "links only"],
                ]}),
            section("splits", "Which games are used for what", table={
                "columns": ["Games", "How many", "What for"],
                "rows": [
                    ["World Cup 2022 group stage", dev_matches, "writing and tuning every rule, and all the Tier B "
                                                                "and C counts"],
                    ["World Cup 2022 knockouts", split_matches.get("test", 0), "Tier A, run once per rule after "
                                                                              "we stopped changing it"],
                    ["Euro 2020", split_matches.get("euro2020", 0), "Tier A again, run once, on a different "
                                                                     "tournament"],
                    ["Three IDSSE games", len(sample["review_matches"]), "the Tier B review clips (picked by us, "
                                                                         "not held out)"],
                ]},
                paragraphs=["If you split the entries themselves (to train and test a text-to-query model, say), keep "
                            "rival definitions of the same idea on the same side, or the model gets tested on the twin "
                            "of something it trained on."]),
            section("tiers", "How each tier is checked", lists=[{"title": None, "items": [
                f"Tier A ({tiers['A']} entries): our rule rebuilds one of StatsBomb's labels from the raw events, "
                "without looking at the label, and we score it with precision and recall. The held-out games were "
                "only run once.",
                f"Tier B ({tiers['B']} entries): no provider labels these. We count the event rules on the group "
                f"stage ({len(events['patterns'])} rules, {events['matches']} games). For the tracking rules we cut "
                f"{t['review_clips']} short clips (up to 5 hits and 2 near misses each) for two of us to label yes, "
                "no or unsure, with the definition on screen and the rule's answer hidden.",
                f"Tier C ({tiers['C']} entries): rival definitions of the same idea run on the same "
                f"{contested['matches']} games, and we compare how much they overlap (Jaccard) and agree (kappa). "
                "Neither side is scored as right.",
            ]}]),
            section("tier_a", "Tier A results", table=tier_a_table(entries), paragraphs=[
                "P is precision and R is recall, both against StatsBomb's own label. Through balls score low on "
                "precision because our rule finds far more of them than StatsBomb marks; that entry's notes have the "
                "numbers."]),
            section("tier_b_events", "Tier B event counts (group stage)", table=tier_b_events(entries)),
            section("tier_b_tracking", "Tier B review clips", table=tracking_table, paragraphs=[
                f"Labelled so far: none of the {t['review_clips']} clips."
                if not any(r["raters"] for r in rows) else
                "The scored labels are in results/tier_b/report.json."]),
            section("tier_c", "Tier C overlaps (group stage)", table=tier_c_table(entries),
                    paragraphs=hard_set_note()),
            section("limits", "What it can't tell you", lists=[{"title": None, "items": [
                line.format(**numbers) for line in LIMITATIONS]}]),
            section("ethics", "Licences and the people in the data", lists=[{"title": None, "items": ETHICS}]),
            section("reproduce", "Running it yourself", table={"columns": ["Command", "What it does"],
                                                               "rows": REPRODUCE}),
            section("cite", "Citing it", paragraphs=[
                f"{' and '.join(AUTHORS)}. TactiBench: a visual and reproducible benchmark of soccer tactical "
                f"queries. COMP 4900 project, Carleton University, 2026. {REPOSITORY}",
                "If you use the review clips, please also cite Bassek, Rein, Weber and Memmert (2025), An integrated "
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
