import argparse
import sys

from .corpus import ROOT, check, summary
from .models import json_schema


def refresh_coverage():
    from .reports import refresh

    if refresh():
        print("coverage matrix, benchmark card and validation report updated")


def validate(args):
    from .reports import stale

    report = check()
    if not report.errors:
        for path in stale(report):
            report.error(path, "is out of date; run python -m tactibench reports")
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


def track(args):
    from .track import count as count_hits, record, save

    report = count_hits()
    save(report)
    print(f"{'pattern':20} {'found':>6}")
    for pattern, hits in report["counts"].items():
        print(f"{pattern:20} {hits:6}")
    record(report)
    print("\nwrote results/tier_b/counts.json and the counts into the entries")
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
    print(f"phrasings: {t['phrasings']} ({t['phrasings_cited']} cited)")
    print(f"\nwrote {JSON_FILE.relative_to(ROOT)} and {CSV_FILE.relative_to(ROOT)}")
    return 0


def reports(args):
    from .reports import refresh

    if not refresh():
        print("fix the validate errors first")
        return 1
    print("wrote results/coverage.json, coverage.csv, benchmark_card.json and validation_report.json")
    return 0


def release(args):
    from .release import ROOT, build, check

    manifest, folder, zip_path = build(args.version, allow_dirty=args.dirty)
    bad = check(folder)
    if bad:
        print("checksums don't match for:", ", ".join(bad))
        return 1
    c = manifest["counts"]
    print(f"TactiBench {args.version} at {manifest['commit'][:7]}{' (with uncommitted changes)' if manifest['dirty'] else ''}")
    print(f"  {len(manifest['files'])} files, {c['entries']} entries, {c['phrasings']} phrasings")
    print(f"  {folder.relative_to(ROOT)}/ and {zip_path.relative_to(ROOT)} (checksums in manifest.json)")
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

    p = commands.add_parser("track", help="run the Tier B tracking rules over three IDSSE games and count their hits")
    p.set_defaults(run=track)

    p = commands.add_parser("compare", help="run the rival Tier C definitions side by side")
    p.add_argument("--split", default="dev", choices=["dev"], help="dev only: this isn't scored, so nothing is held out for it")
    p.set_defaults(run=compare)

    p = commands.add_parser("count", help="run the Tier B event rules and count their hits")
    p.add_argument("--split", default="dev", choices=["dev"])
    p.set_defaults(run=count)

    p = commands.add_parser("coverage", help="write the coverage matrix to results/coverage.json and .csv")
    p.set_defaults(run=coverage)

    p = commands.add_parser("reports", help="rewrite the coverage matrix, benchmark card and validation report")
    p.set_defaults(run=reports)

    p = commands.add_parser("release", help="bundle corpus, schema and results into release/ with a checksum manifest")
    p.add_argument("--version", required=True, help="e.g. 0.1.0")
    p.add_argument("--dirty", action="store_true", help="bundle even with uncommitted changes")
    p.set_defaults(run=release)

    p = commands.add_parser("card", help="write the benchmark card to results/benchmark_card.json")
    p.set_defaults(run=card)

    p = commands.add_parser("serve", help="run the JSON API over entries, evidence and results")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(run=serve)

    p = commands.add_parser("schema", help="write schema/entry.schema.json")
    p.set_defaults(run=schema)

    args = parser.parse_args()
    sys.exit(args.run(args))


if __name__ == "__main__":
    main()
