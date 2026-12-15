import argparse
import sys

from .corpus import ROOT, check, summary
from .models import json_schema


def validate(args):
    report = check()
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

    p = commands.add_parser("schema", help="write schema/entry.schema.json")
    p.set_defaults(run=schema)

    args = parser.parse_args()
    sys.exit(args.run(args))


if __name__ == "__main__":
    main()
