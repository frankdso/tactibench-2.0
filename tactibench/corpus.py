import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from .models import Entry, Source

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
DATASETS_FILE = ROOT / "src" / "data" / "datasets.json"
GOAL = 40


@dataclass
class Report:
    entries: dict[str, Entry] = field(default_factory=dict)
    sources: dict[str, Source] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, where, message):
        self.errors.append(f"{where}: {message}")

    def warn(self, where, message):
        self.warnings.append(f"{where}: {message}")


def short(error: ValidationError):
    lines = []
    for e in error.errors():
        where = ".".join(str(part) for part in e["loc"])
        message = e["msg"].removeprefix("Value error, ")
        lines.append(f"{where}: {message}" if where else message)
    return lines


def load_folder(folder, model, report):
    loaded = {}
    for path in sorted(folder.glob("*.json")):
        name = f"{folder.name}/{path.name}"
        try:
            raw = json.loads(path.read_text())
        except json.JSONDecodeError as e:
            report.error(name, f"not valid JSON ({e})")
            continue
        try:
            item = model.model_validate(raw)
        except ValidationError as e:
            for line in short(e):
                report.error(name, line)
            continue

        item_id = item.pattern_id if model is Entry else item.source_id
        if item_id != path.stem:
            report.error(name, f"file name should be {item_id}.json")
        loaded[item_id] = item
    return loaded


def check(corpus=CORPUS):
    report = Report()
    report.sources = load_folder(corpus / "sources", Source, report)
    report.entries = load_folder(corpus / "entries", Entry, report)

    datasets = set(json.loads(DATASETS_FILE.read_text())) if DATASETS_FILE.exists() else set()
    cited = set()

    for pid, entry in report.entries.items():
        where = f"entries/{pid}.json"

        citations = list(entry.definition.citations)
        citations += [p.citation for p in entry.phrasings if p.citation]
        for c in citations:
            cited.add(c.source_id)
            if c.source_id not in report.sources:
                report.error(where, f"cites unknown source {c.source_id}")

        for other in entry.conflicts_with + entry.related:
            if other not in report.entries:
                report.error(where, f"links to missing entry {other}")
        for other in entry.conflicts_with:
            if other in report.entries and pid not in report.entries[other].conflicts_with:
                report.error(where, f"conflicts with {other}, but {other} doesn't list it back")

        for d in entry.evidence.datasets:
            if datasets and d not in datasets:
                report.error(where, f"unknown dataset {d}")

        if entry.evidence.tier == "A" and entry.query.status != "executed":
            report.warn(where, "tier A but the query hasn't been run against the flag yet")

    # the labelling page must show raters the definitions as they are now
    clips = ROOT / "public" / "verify" / "clips.json"
    if corpus == CORPUS and clips.exists():
        shown = json.loads(clips.read_text()).get("definitions", {})
        for pid, d in shown.items():
            entry = report.entries.get(pid)
            if entry and (d["title"], d["text"]) != (entry.title, entry.definition.text):
                report.error("public/verify/clips.json", f"shows an out-of-date definition of {pid}; redraw the sample")

    for sid in report.sources:
        if sid not in cited:
            report.warn(f"sources/{sid}.json", "not cited by any entry")

    return report


def summary(report):
    entries = report.entries.values()
    frozen = sum(e.review.status == "frozen" for e in entries)
    families = Counter(e.family for e in entries)
    tiers = Counter(e.evidence.tier for e in entries)
    phrasings = [p for e in entries for p in e.phrasings]
    cited = sum(p.origin == "cited" for p in phrasings)
    return [
        f"{len(report.entries)} entries ({frozen} frozen, goal {GOAL}), {len(report.sources)} sources",
        "families: " + ", ".join(f"{k} {v}" for k, v in sorted(families.items())),
        "tiers: " + ", ".join(f"{k} {v}" for k, v in sorted(tiers.items())),
        f"phrasings: {len(phrasings)} ({cited} cited)",
    ]
