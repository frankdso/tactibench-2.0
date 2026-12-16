"""Bundle a versioned release: the corpus, schema, results and review clips, with a manifest of checksums."""

import hashlib
import json
import re
import subprocess
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "release"
FOLDERS = ["corpus", "schema", "results"]
EXTRA = ["LICENSE", "public/verify/clips.json"]
DATA = {
    "statsbomb_open_data": "1.1.0 (not included; download with python -m tactibench run)",
    "idsse_tracking": "Bassek et al. 2025, CC BY 4.0 (review clips only, in public/verify/clips.json)",
}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def tracked():
    files = git("ls-files", *FOLDERS, *EXTRA).splitlines()
    return sorted(f for f in files if (ROOT / f).is_file())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def counts():
    entries = [json.loads(p.read_text()) for p in sorted((ROOT / "corpus/entries").glob("*.json"))]
    hard = ROOT / "results/tier_c/hard_set.json"
    return {
        "entries": len(entries),
        "sources": len(list((ROOT / "corpus/sources").glob("*.json"))),
        "tiers": dict(sorted(Counter(e["evidence"]["tier"] for e in entries).items())),
        "review_status": dict(sorted(Counter(e["review"]["status"] for e in entries).items())),
        "phrasings": sum(len(e["phrasings"]) for e in entries),
        "hard_set_cases": len(json.loads(hard.read_text())["cases"]) if hard.exists() else 0,
    }


def build(version, allow_dirty=False):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(f"version should look like 0.1.0, not {version}")
    changed = git("status", "--porcelain", "--", *FOLDERS, *EXTRA)
    if changed and not allow_dirty:
        raise SystemExit("commit these first, so the manifest's commit matches what's bundled:\n" + changed)

    name = f"tactibench-{version}"
    folder = OUT / name
    files = tracked()
    manifest = {
        "name": "TactiBench",
        "version": version,
        "commit": git("rev-parse", "HEAD"),
        "dirty": bool(changed),
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "licence": "code MIT; corpus and results CC BY 4.0 (corpus/LICENSE); data keeps its own licences",
        "data": DATA,
        "counts": counts(),
        "files": [{"path": f, "bytes": (ROOT / f).stat().st_size, "sha256": sha256(ROOT / f)} for f in files],
    }

    zip_path = OUT / f"{name}.zip"
    OUT.mkdir(exist_ok=True)
    if folder.exists():
        for old in sorted(folder.rglob("*"), reverse=True):
            old.unlink() if old.is_file() else old.rmdir()
    for f in files:
        target = folder / f
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / f).read_bytes())
    text = json.dumps(manifest, indent=2) + "\n"
    (folder / "manifest.json").write_text(text)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(ROOT / f, f"{name}/{f}")
        z.writestr(f"{name}/manifest.json", text)
    return manifest, folder, zip_path


def check(folder):
    """Re-hash a release folder against its manifest. Returns the paths that don't match."""
    manifest = json.loads((Path(folder) / "manifest.json").read_text())
    bad = []
    for f in manifest["files"]:
        path = Path(folder) / f["path"]
        if not path.exists() or sha256(path) != f["sha256"]:
            bad.append(f["path"])
    return bad
