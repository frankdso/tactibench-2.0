import argparse
import sys

from .corpus import ROOT, check, summary
from .models import json_schema


def refresh_coverage():
    from .card import save as save_card
    from .coverage import save

    save()
    save_card()
    print("coverage matrix and benchmark card updated")


def validate(args):
    from .coverage import stale

    from .card import stale as card_stale

    report = check()
    if not report.errors and stale(report):
        report.error("results/coverage.json", "is out of date; run python -m tactibench coverage")
    if not report.errors and card_stale(report):
        report.error("results/benchmark_card.json", "is out of date; run python -m tactibench card")
    for line in report.errors:
        print("error  ", line)
    for line in report.warnings:
        print("warning", line)
    if report.errors or report.warnings:
        print()
    for line in summary(report):
        print(line)

    if report.errors or (args.strict and report.warnings):
        print(f"\n{len(report.errors)} errors, {len(report.warnings)} warnings")
        return 1
    print("\nok")
    return 0


def schema(args):
    out = ROOT / "schema" / "entry.schema.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json_schema() + "\n")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


def run(args):
    from .detectors import DETECTORS
    from .evaluate import record, results_file, run as run_detector, save
    from .splits import HELD_OUT

    patterns = list(DETECTORS) if args.pattern == "all" else [args.pattern]
    if args.split in HELD_OUT and not args.final:
        print(f"{args.split} is held out. Freeze the rule, then run again with --final (once).")
        return 1

    print(f"{'pattern':20} {'matches':>7} {'flags':>6} {'found':>6} {'P':>6} {'R':>6} {'F1':>6}")
    for pattern in patterns:
        if args.final and results_file(pattern, args.split).exists():
            print(f"{pattern:20} already run on {args.split}; not running again")
            continue
        r = run_detector(pattern, args.split)
        print(f"{pattern:20} {r['matches']:7} {r['flags']:6} {r['found']:6} {r['precision']:6} {r['recall']:6} {r['f1']:6}")
        save(r)
        if args.final:
            record(r)
    if args.final:
        refresh_coverage()
    return 0


def sample(args):
    from .tracking_detectors import RULES
    from .verify import OUT, build, record_sample

    if args.refresh:
        from .verify import refresh
        print("definitions re-embedded; sample is now", refresh())
        refresh_coverage()
        return 0
    if (OUT / "sample.json").exists() and not args.again:
        print("results/tier_b/sample.json already exists; the sample is drawn once. Use --again to redraw.")
        return 1
    counts, chosen = build(list(RULES), hits_each=args.hits, near_each=args.near)
    print(f"{'pattern':20} {'hits':>6} {'near':>6}")
    for pattern, c in counts.items():
        print(f"{pattern:20} {c['hits']:6} {c['near_misses']:6}")
    record_sample(counts, chosen)
    print(f"{len(chosen)} clips written to public/verify/clips.json; label them at /verify.html")
    refresh_coverage()
    return 0


def agreement(args):
    from .verify import record_agreement, score

    report = score()
    if not report["raters"]:
        print("No label files in results/tier_b/labels/ yet.")
        return 1
    print("raters:", ", ".join(report["raters"]))
    if len(report["raters"]) < report["min_raters"]:
        print(f"Only {len(report['raters'])} rater(s); precision needs {report['min_raters']}.")
    print(f"{'pattern':20} {'hits':>5} {'yes':>5} {'no':>5} {'?':>5} {'P':>6} {'kappa':>6}")
    for pattern, row in report["patterns"].items():
        hit = row["hit"]
        print(f"{pattern:20} {hit['windows']:5} {hit['confirmed']:5} {hit['rejected']:5} {hit['unclear']:5} "
              f"{row['precision'] if row['precision'] is not None else '-':>6} "
              f"{row['kappa'] if row['kappa'] is not None else '-':>6}")
    print("overall kappa:", report.get("kappa"))
    record_agreement(report)
    refresh_coverage()
    return 0


def compare(args):
    from .contested import compare as run_groups, record, save

    report = run_groups(args.split)
    path = save(report)
    for group, row in report["groups"].items():
        print(f"\n{group}: {row['unit']} ({row['pool']} in all)")
        for rule, count in row["counts"].items():
            print(f"  {rule:42} {count:6}")
        for pair in row["pairs"]:
            print(f"  {pair['first']} / {pair['second']}: both {pair['both']}, "
                  f"jaccard {pair['jaccard']}, kappa {pair['kappa']}")
    record(report, path)
    print(f"\nwrote {path.relative_to(ROOT)} and the overlaps into the entries")
    refresh_coverage()
    return 0


def count(args):
    from .event_rules import count as count_hits, record, save

    report = count_hits(args.split)
    path = save(report)
    print(f"{'pattern':22} {'hits':>6} {'per match':>10}")
    for pattern, row in report["patterns"].items():
        print(f"{pattern:22} {row['hits']:6} {row['per_match']:10}  ({row['unit']})")
    record(report, path)
    print(f"\nwrote {path.relative_to(ROOT)} and the counts into the entries")
    refresh_coverage()
    return 0


def coverage(args):
    from .coverage import CSV_FILE, JSON_FILE, save

    matrix = save()
    t = matrix["totals"]
    print(f"{'tier':5} " + " ".join(f"{a:>16}" for a in ("provider_labels", "events", "tracking", "none")))
    for tier, row in t["tier_by_availability"].items():
        print(f"{tier:5} " + " ".join(f"{row.get(a, 0):16}" for a in ("provider_labels", "events", "tracking", "none")))
    print()
    print("query status:", ", ".join(f"{k} {v}" for k, v in t["query_status"].items()))
    print("evidence:", ", ".join(f"{k} {v}" for k, v in t["evidence"].items()))
    print(f"phrasings: {t['phrasings']} ({t['phrasings_cited']} cited, {t['phrasings_audited']} audited)")
    print(f"\nwrote {JSON_FILE.relative_to(ROOT)} and {CSV_FILE.relative_to(ROOT)}")
    return 0


def card(args):
    from .card import OUT, save

    c = save()
    print(c["summary"])
    print(f"{len(c['sections'])} sections; wrote {OUT.relative_to(ROOT)}")
    return 0


def serve(args):
    from .api import serve as run_server

    run_server(args.host, args.port)
    return 0


def main():
    parser = argparse.ArgumentParser(prog="tactibench")
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("validate", help="check every entry and source")
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p.set_defaults(run=validate)

    p = commands.add_parser("run", help="score a Tier A detector against StatsBomb's flag")
    p.add_argument("pattern", help="an entry id, or 'all'")
    p.add_argument("--split", default="dev", choices=["dev", "test", "euro2020"])
    p.add_argument("--final", action="store_true", help="the one held-out run; records the result in the entry")
    p.set_defaults(run=run)

    p = commands.add_parser("sample", help="draw the Tier B verification sample from IDSSE tracking")
    p.add_argument("--hits", type=int, default=5, help="hits per pattern")
    p.add_argument("--near", type=int, default=2, help="near-misses per pattern")
    p.add_argument("--again", action="store_true", help="redraw even though a sample exists")
    p.add_argument("--refresh", action="store_true", help="re-embed current definitions without redrawing")
    p.set_defaults(run=sample)

    p = commands.add_parser("agreement", help="score the Tier B labels in results/tier_b/labels/")
    p.set_defaults(run=agreement)

    p = commands.add_parser("compare", help="run the rival Tier C definitions side by side")
    p.add_argument("--split", default="dev", choices=["dev"], help="dev only: this isn't scored, so nothing is held out for it")
    p.set_defaults(run=compare)

    p = commands.add_parser("count", help="run the Tier B event rules and count their hits")
    p.add_argument("--split", default="dev", choices=["dev"])
    p.set_defaults(run=count)

    p = commands.add_parser("coverage", help="write the coverage matrix to results/coverage.json and .csv")
    p.set_defaults(run=coverage)

    p = commands.add_parser("card", help="write the benchmark card to results/benchmark_card.json")
    p.set_defaults(run=card)

    p = commands.add_parser("serve", help="run the JSON API over entries, evidence and review records")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(run=serve)

    p = commands.add_parser("schema", help="write schema/entry.schema.json")
    p.set_defaults(run=schema)

    args = parser.parse_args()
    sys.exit(args.run(args))


if __name__ == "__main__":
    main()
