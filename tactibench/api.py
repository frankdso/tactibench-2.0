"""A small read-mostly JSON API over the corpus, the evidence behind each entry and the review records.

python -m tactibench serve            -> http://localhost:8000/api
"""

import json
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import verify
from .corpus import CORPUS, ROOT

RESULTS = ROOT / "results"
LABELS = verify.OUT / "labels"
ANSWERS = {"yes", "no", "unsure"}
MAX_BODY = 1_000_000


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def read(path):
    if not path.is_file():
        shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.name
        raise Problem(404, f"{shown} not found")
    return json.loads(path.read_text())


def entry(pid):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", pid):
        raise Problem(404, f"no entry {pid}")
    return read(CORPUS / "entries" / f"{pid}.json")


def all_entries():
    return [json.loads(p.read_text()) for p in sorted((CORPUS / "entries").glob("*.json"))]


def summary(e):
    ev = e["evidence"]
    return {
        "pattern_id": e["pattern_id"],
        "title": e["title"],
        "family": e["family"],
        "tier": ev["tier"],
        "availability": ev["availability"],
        "status": e["review"]["status"],
        "query_status": e["query"]["status"],
        "conflicts_with": e["conflicts_with"],
        "url": f"/api/entries/{e['pattern_id']}",
    }


def list_entries(query):
    if query.get("full"):
        full = all_entries()
        return {"count": len(full), "entries": full}
    rows = [summary(e) for e in all_entries()]
    for key in ("tier", "family", "status", "availability"):
        if key in query:
            rows = [r for r in rows if r[key] == query[key]]
    if "q" in query:
        words = query["q"].lower()
        rows = [r for r in rows if words in r["title"].lower() or words in r["pattern_id"]]
    return {"count": len(rows), "entries": rows}


def result_file(rel):
    path = (ROOT / rel).resolve()
    if not path.is_relative_to(RESULTS.resolve()) or path.suffix != ".json":
        raise Problem(404, f"{rel} isn't a results file")
    return read(path)


def evidence(pid):
    """The entry's evidence block, plus the results files it points to, so the numbers come with
    their match ids, split and run time."""
    ev = entry(pid)["evidence"]
    files = {r["results_file"] for r in ev.get("results", []) if r.get("results_file")}
    files |= {o["results_file"] for o in ev.get("overlaps", []) if o.get("results_file")}
    for part in ("hits", "verification"):
        if ev.get(part):
            files |= {ev[part].get(k) for k in ("results_file", "sample_file", "report_file")} - {None}

    linked = {}
    for rel in sorted(files):
        data = result_file(rel)
        if rel.startswith("results/events/"):
            data = {**data, "patterns": {pid: data["patterns"].get(pid)}}
        elif rel.startswith("results/contested/"):
            data = {**data, "groups": {g: row for g, row in data["groups"].items() if pid in row["counts"]}}
        elif rel.endswith("sample.json"):
            data = {**data, "windows": [w for w in data["windows"] if w["pattern"] == pid]}
        elif rel.endswith("report.json"):
            data = {**data, "patterns": {pid: data["patterns"].get(pid)}}
        linked[rel] = data
    return {"pattern_id": pid, "evidence": ev, "files": linked}


def sources():
    rows = [json.loads(p.read_text()) for p in sorted((CORPUS / "sources").glob("*.json"))]
    return {"count": len(rows), "sources": rows}


def source(sid):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", sid):
        raise Problem(404, f"no source {sid}")
    return read(CORPUS / "sources" / f"{sid}.json")


def coverage(query):
    from .coverage import JSON_FILE

    matrix = read(JSON_FILE)
    rows = matrix["rows"]
    for key in ("tier", "family", "availability", "query_status", "evaluator", "conflict_group"):
        if key in query:
            rows = [r for r in rows if str(r[key]) == query[key]]
    if "evidence" in query:
        rows = [r for r in rows if query["evidence"] in r["evidence"]]
    return {**matrix, "count": len(rows), "rows": rows}


def hard_set():
    from .hardset import SET_FILE

    return read(SET_FILE)


def hard_scene(case_id):
    from .hardset import scene

    case = next((c for c in hard_set()["cases"] if c["case"] == case_id), None)
    if case is None:
        raise Problem(404, f"no case {case_id}")
    try:
        return scene(case)
    except (OSError, ValueError) as e:
        raise Problem(503, f"needs the StatsBomb open data on this machine; run python -m tactibench run all "
                           f"--split dev once to download it ({e.__class__.__name__})")


def rulings():
    from .hardset import RULINGS, score

    try:
        result = score(RULINGS)
    except SystemExit as e:
        raise Problem(409, str(e))
    return result


def reviewer_file(name, folder):
    slug = re.sub(r"\W+", "_", name.strip().lower()).strip("_")
    if not slug:
        raise Problem(400, "a name is needed")
    return folder / f"{slug}.json"


def rulings_of(name):
    from .hardset import RULINGS

    return read(reviewer_file(name, RULINGS))


def save_rulings(body):
    from . import hardset

    hard = hard_set()
    problems = hardset.check_rulings(body, hard)
    if problems:
        status = 409 if any("hard set" in p and "current one" in p for p in problems) else 400
        raise Problem(status, "; ".join(problems[:5]))
    path = reviewer_file(body["reviewer"], hardset.RULINGS)
    record = {"set": hard["set"], "reviewer": body["reviewer"].strip(),
              "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "rulings": {c: {"answer": r["answer"], "note": r.get("note", "").strip()}
                          for c, r in sorted(body["rulings"].items())}}
    hardset.RULINGS.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    refresh_reports()
    return {"saved": f"/api/hardset/rulings/{path.stem}", "ruled": len(record["rulings"]), "score": rulings()}


def save_audits(pid, body):
    """Record phrasing audits on an entry: [{index, text, same_meaning, notes}], checked by one person."""
    from pydantic import ValidationError

    from .models import Entry

    if not isinstance(body, dict) or not isinstance(body.get("checked_by"), str) or not body["checked_by"].strip():
        raise Problem(400, "checked_by needs a name")
    audits = body.get("audits")
    if not isinstance(audits, list) or not audits:
        raise Problem(400, "audits should be a list of {index, text, same_meaning, notes}")
    raw = entry(pid)
    phrasings = raw["phrasings"]
    for a in audits:
        if not isinstance(a, dict) or not isinstance(a.get("index"), int) or not 0 <= a["index"] < len(phrasings):
            raise Problem(400, "each audit needs the index of a phrasing")
        if a.get("text") != phrasings[a["index"]]["text"]:
            raise Problem(409, f"phrasing {a['index']} has changed since you read it; reload")
        if not isinstance(a.get("same_meaning"), bool):
            raise Problem(400, "same_meaning must be true or false")
        audit = {"checked_by": body["checked_by"].strip(), "same_meaning": a["same_meaning"]}
        if isinstance(a.get("notes"), str) and a["notes"].strip():
            audit["notes"] = a["notes"].strip()
        phrasings[a["index"]]["audit"] = audit
    try:
        Entry.model_validate(raw)
    except ValidationError as e:
        raise Problem(400, str(e.errors()[0]["msg"]))
    (CORPUS / "entries" / f"{pid}.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
    refresh_reports()
    return {"saved": len(audits), "entry": f"/api/entries/{pid}"}


def refresh_reports():
    from .reports import refresh

    refresh()


def scores(labels):
    try:
        return verify.score(labels=labels, save=False)
    except SystemExit as e:
        raise Problem(409, str(e))


def review():
    sample = read(verify.OUT / "sample.json")
    return {
        "sample": sample["sample"],
        "seed": sample["seed"],
        "review_matches": sample["review_matches"],
        "counts": sample["counts"],
        "clips": len(sample["windows"]),
        "raters": [r["rater"] for r in raters()],
        "score": scores(LABELS),
    }


def clips(query):
    data = read(verify.CLIPS)
    windows = {w["clip"]: w for w in read(verify.OUT / "sample.json")["windows"]}
    rows = [{**windows[c["clip"]], "url": f"/api/review/clips/{c['clip']}"} for c in data["clips"]]
    for key in ("pattern", "kind", "match"):
        if key in query:
            rows = [r for r in rows if r[key] == query[key]]
    return {"sample": data["sample"], "attribution": data["attribution"], "count": len(rows), "clips": rows}


def clip(cid):
    data = read(verify.CLIPS)
    for c in data["clips"]:
        if c["clip"] == cid:
            return {"sample": data["sample"], "attribution": data["attribution"],
                    "definition": data["definitions"][c["pattern"]], **c}
    raise Problem(404, f"no clip {cid}")


def rater_file(name):
    slug = re.sub(r"\W+", "_", name.strip().lower()).strip("_")
    if not slug:
        raise Problem(400, "rater needs a name")
    return LABELS / f"{slug}.json"


def raters():
    rows = []
    for path in sorted(LABELS.glob("*.json")):
        data = json.loads(path.read_text())
        rows.append({"rater": data["rater"], "sample": data.get("sample"), "labelled": len(data["labels"]),
                     "exported_at": data.get("exported_at"), "url": f"/api/review/labels/{path.stem}"})
    return rows


def labels_of(name):
    return read(rater_file(name))


def save_labels(body):
    """Store one rater's labels (the file Verify's Export button makes). Refused unless it labels the
    current sample with known clips and yes/no/unsure answers."""
    if not isinstance(body, dict):
        raise Problem(400, "send a JSON object")
    sample = read(verify.OUT / "sample.json")
    if body.get("sample") != sample["sample"]:
        raise Problem(409, f"these labels are for sample {body.get('sample')}, the current one is {sample['sample']}")
    rater = body.get("rater")
    if not isinstance(rater, str):
        raise Problem(400, "rater needs a name")
    path = rater_file(rater)

    labels = body.get("labels")
    if not isinstance(labels, dict) or not labels:
        raise Problem(400, "labels should be an object of clip -> answer")
    known = {w["clip"] for w in sample["windows"]}
    unknown = sorted(set(labels) - known)
    if unknown:
        raise Problem(400, f"not in this sample: {', '.join(unknown[:5])}")
    bad = sorted(c for c, a in labels.items() if a not in ANSWERS)
    if bad:
        raise Problem(400, f"answers must be yes, no or unsure: {', '.join(bad[:5])}")

    record = {"sample": sample["sample"], "rater": rater.strip(),
              "exported_at": body.get("exported_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "labels": dict(sorted(labels.items()))}
    LABELS.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")
    if LABELS == verify.OUT / "labels":
        refresh_reports()
    return {"saved": f"/api/review/labels/{path.stem}", "labelled": len(labels), "score": scores(LABELS)}


ROUTES = [
    ("GET", r"/api/?", lambda q: INDEX),
    ("GET", r"/api/entries", list_entries),
    ("GET", r"/api/entries/([^/]+)", lambda q, pid: entry(pid)),
    ("GET", r"/api/entries/([^/]+)/evidence", lambda q, pid: evidence(pid)),
    ("GET", r"/api/sources", lambda q: sources()),
    ("GET", r"/api/sources/([^/]+)", lambda q, sid: source(sid)),
    ("GET", r"/api/results/(.+)", lambda q, rel: result_file(f"results/{rel}")),
    ("GET", r"/api/coverage", coverage),
    ("GET", r"/api/card", lambda q: read(ROOT / "results" / "benchmark_card.json")),
    ("GET", r"/api/review", lambda q: review()),
    ("GET", r"/api/review/clips", clips),
    ("GET", r"/api/review/clips/([^/]+)", lambda q, cid: clip(cid)),
    ("GET", r"/api/review/labels", lambda q: {"raters": raters()}),
    ("GET", r"/api/review/labels/([^/]+)", lambda q, name: labels_of(name)),
    ("POST", r"/api/review/labels", None),
    ("GET", r"/api/hardset", lambda q: hard_set()),
    ("GET", r"/api/hardset/cases/([^/]+)/scene", lambda q, cid: hard_scene(cid)),
    ("GET", r"/api/hardset/rulings", lambda q: rulings()),
    ("GET", r"/api/hardset/rulings/([^/]+)", lambda q, name: rulings_of(name)),
    ("POST", r"/api/hardset/rulings", "rulings"),
    ("POST", r"/api/entries/([^/]+)/audits", "audits"),
]

INDEX = {
    "name": "TactiBench API",
    "endpoints": {
        "GET /api/entries": "every entry, short form; filter with ?tier= &family= &status= &availability= &q=; ?full=1 for whole entries",
        "GET /api/entries/{id}": "one entry as stored in corpus/entries",
        "GET /api/entries/{id}/evidence": "its evidence block with the results files it cites (match ids, split, run time)",
        "GET /api/sources": "every source",
        "GET /api/sources/{id}": "one source",
        "GET /api/results/{path}": "any file under results/, e.g. through_ball.dev.json",
        "GET /api/coverage": "the coverage matrix; filter rows with ?tier= &family= &availability= &query_status= &evaluator= &evidence=",
        "GET /api/card": "the benchmark card",
        "GET /api/review": "the Tier B review sample, who has labelled it and the current scores",
        "GET /api/review/clips": "the sampled clips without positions; filter with ?pattern= &kind= &match=",
        "GET /api/review/clips/{clip}": "one clip with positions and the definition raters see",
        "GET /api/review/labels": "who has sent labels",
        "GET /api/review/labels/{rater}": "one rater's labels",
        "POST /api/review/labels": "send the file Verify's Export button makes: {sample, rater, labels}",
        "GET /api/hardset": "the Tier C hard set: cases where rival readings disagree",
        "GET /api/hardset/cases/{case}/scene": "the moment as a pitch scene, built from your local StatsBomb download",
        "GET /api/hardset/rulings": "rulings so far, scored per idea",
        "GET /api/hardset/rulings/{reviewer}": "one reviewer's rulings",
        "POST /api/hardset/rulings": "send rulings: {set, reviewer, rulings: {case: {answer: yes|no|depends, note}}}",
        "POST /api/entries/{id}/audits": "record phrasing audits: {checked_by, audits: [{index, text, same_meaning, notes}]}",
    },
}


def handle(method, url, body=None):
    """Returns (status, payload). Split from the HTTP handler so the tests can call it directly."""
    parts = urlparse(url)
    query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
    path = parts.path.rstrip("/") or "/"
    found = False
    try:
        for verb, pattern, fn in ROUTES:
            m = re.fullmatch(pattern, path)
            if not m:
                continue
            found = True
            if verb != method:
                continue
            if fn is None:
                return 201, save_labels(body)
            if fn == "rulings":
                return 201, save_rulings(body)
            if fn == "audits":
                return 201, save_audits(*m.groups(), body)
            return 200, fn(query, *m.groups())
        if found:
            return 405, {"error": f"{method} not allowed on {path}"}
        return 404, {"error": f"nothing at {path}; see /api"}
    except Problem as e:
        return e.status, {"error": str(e)}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, payload):
        data = json.dumps(payload, indent=2, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send(*handle("GET", self.path))

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            return self.send(413, {"error": "too big"})
        try:
            body = json.loads(self.rfile.read(size) or b"null")
        except json.JSONDecodeError as e:
            return self.send(400, {"error": f"not valid JSON ({e})"})
        self.send(*handle("POST", self.path, body))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def serve(host="127.0.0.1", port=8000):
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"TactiBench API on http://{host}:{server.server_port}/api  (ctrl-c to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
