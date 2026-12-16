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


def reports(args):
    from .reports import refresh

    if not refresh():
        print("fix the validate errors first")
        return 1
    print("wrote results/coverage.json, coverage.csv, benchmark_card.json and validation_report.json")
    return 0


def hardset(args):
    from .hardset import SET_FILE, draw

    if SET_FILE.exists() and not args.again:
        print("results/tier_c/hard_set.json already exists; it is drawn once. Use --again to redraw.")
        return 1
    payload = draw(per_group=args.per_group)
    print(f"hard set {payload['set']}: {len(payload['cases'])} cases where rival readings disagree")
    for group, n in payload["disagreements_found"].items():
        print(f"  {group:18} {n:6} disagreements on dev")
    refresh_coverage()
    return 0


def review(args):
    import json

    from pydantic import ValidationError

    from .corpus import CORPUS
    from .models import Entry

    path = CORPUS / "entries" / f"{args.pattern}.json"
    if not path.exists():
        print(f"no entry {args.pattern}")
        return 1
    raw = json.loads(path.read_text())
    reviewers = sorted(set(raw.get("review", {}).get("reviewers", [])) | {b.strip() for b in args.by if b.strip()})
    if args.status in ("reviewed", "frozen") and len(reviewers) < 2:
        print(f"{args.status} needs two reviewers (--by A --by B); has {len(reviewers)}")
        return 1
    v = raw["evidence"].get("verification")
    if args.status == "frozen" and v and len(v.get("raters", [])) < 2:
        print("its review clips need labels from two raters first (python -m tactibench agreement)")
        return 1
    raw["review"] = {**raw.get("review", {}), "status": args.status, "reviewers": reviewers}
    try:
        Entry.model_validate(raw)
    except ValidationError as e:
        print(f"can't mark {args.pattern} {args.status}:")
        for err in e.errors():
            for problem in err["msg"].removeprefix("Value error, ").split("; "):
                print("  ", problem)
        return 1
    path.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
    print(f"{args.pattern} is now {args.status} (reviewers: {', '.join(reviewers)})")
    refresh_coverage()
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
    print(f"  {len(manifest['files'])} files, {c['entries']} entries, {c['phrasings']} phrasings, {c['hard_set_cases']} hard set cases")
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

    p = commands.add_parser("reports", help="rewrite the coverage matrix, benchmark card and validation report")
    p.set_defaults(run=reports)

    p = commands.add_parser("hardset", help="draw the Tier C hard set: cases where rival readings disagree")
    p.add_argument("--per-group", type=int, default=3)
    p.add_argument("--again", action="store_true", help="redraw even though a hard set exists")
    p.set_defaults(run=hardset)

    p = commands.add_parser("review", help="set an entry's review status (in_review, reviewed, frozen)")
    p.add_argument("pattern")
    p.add_argument("status", choices=["draft", "in_review", "reviewed", "frozen"])
    p.add_argument("--by", action="append", default=[], help="a reviewer's name; repeat for each")
    p.set_defaults(run=review)

    p = commands.add_parser("release", help="bundle corpus, schema and results into release/ with a checksum manifest")
    p.add_argument("--version", required=True, help="e.g. 0.1.0")
    p.add_argument("--dirty", action="store_true", help="bundle even with uncommitted changes")
    p.set_defaults(run=release)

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
