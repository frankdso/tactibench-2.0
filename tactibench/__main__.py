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


def main():
    parser = argparse.ArgumentParser(prog="tactibench")
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("validate", help="check every entry and source")
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p.set_defaults(run=validate)

    p = commands.add_parser("schema", help="write schema/entry.schema.json")
    p.set_defaults(run=schema)

    args = parser.parse_args()
    sys.exit(args.run(args))


if __name__ == "__main__":
    main()
