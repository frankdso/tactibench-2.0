"""A small read-only JSON API over the corpus and the evidence behind each entry.

python -m tactibench serve            -> http://localhost:8000/api
"""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Only the standard library here, so the same code runs as a Vercel function with nothing to install.
ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
RESULTS = ROOT / "results"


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
        "query_status": e["query"]["status"],
        "conflicts_with": e["conflicts_with"],
        "url": f"/api/entries/{e['pattern_id']}",
    }


def list_entries(query):
    if query.get("full"):
        full = all_entries()
        return {"count": len(full), "entries": full}
    rows = [summary(e) for e in all_entries()]
    for key in ("tier", "family", "availability"):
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
            files |= {ev[part].get(k) for k in ("results_file", "counts_file")} - {None}

    linked = {}
    for rel in sorted(files):
        data = result_file(rel)
        if rel.startswith("results/events/"):
            data = {**data, "patterns": {pid: data["patterns"].get(pid)}}
        elif rel.startswith("results/contested/"):
            data = {**data, "groups": {g: row for g, row in data["groups"].items() if pid in row["counts"]}}
        elif rel.startswith("results/tier_b/"):
            data = {**data, "counts": {pid: data["counts"].get(pid)}}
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
    matrix = read(RESULTS / "coverage.json")
    rows = matrix["rows"]
    for key in ("tier", "family", "availability", "query_status", "evaluator", "conflict_group"):
        if key in query:
            rows = [r for r in rows if str(r[key]) == query[key]]
    if "evidence" in query:
        rows = [r for r in rows if query["evidence"] in r["evidence"]]
    return {**matrix, "count": len(rows), "rows": rows}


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
]

INDEX = {
    "name": "TactiBench API",
    "endpoints": {
        "GET /api/entries": "every entry, short form; filter with ?tier= &family= &availability= &q=; ?full=1 for whole entries",
        "GET /api/entries/{id}": "one entry as stored in corpus/entries",
        "GET /api/entries/{id}/evidence": "its evidence block with the results files it cites (match ids, split, run time)",
        "GET /api/sources": "every source",
        "GET /api/sources/{id}": "one source",
        "GET /api/results/{path}": "any file under results/, e.g. through_ball.dev.json",
        "GET /api/coverage": "the coverage matrix; filter rows with ?tier= &family= &availability= &query_status= &evaluator= &evidence=",
        "GET /api/card": "the benchmark card",
    },
}


def handle(method, url):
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

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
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
