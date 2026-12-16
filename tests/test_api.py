import json
import threading
import urllib.error
import urllib.request

import pytest

from tactibench import api


def get(url):
    return api.handle("GET", url)


def test_index_lists_endpoints():
    status, body = get("/api")
    assert status == 200
    assert "GET /api/entries" in body["endpoints"]


def test_entries_and_filters():
    status, body = get("/api/entries")
    assert status == 200 and body["count"] == 60
    _, tier_a = get("/api/entries?tier=A")
    assert tier_a["count"] == 8 and all(e["tier"] == "A" for e in tier_a["entries"])
    _, found = get("/api/entries?q=through")
    assert any(e["pattern_id"] == "through_ball" for e in found["entries"])


def test_one_entry_and_unknown():
    status, body = get("/api/entries/through_ball")
    assert status == 200 and body["pattern_id"] == "through_ball"
    assert get("/api/entries/nope")[0] == 404
    assert get("/api/entries/..%2Fsources%2Fx")[0] == 404


def test_evidence_brings_its_results_files():
    status, body = get("/api/entries/through_ball/evidence")
    assert status == 200
    files = body["files"]
    assert "results/through_ball.test.json" in files
    assert all("match_id" in row for row in files["results/through_ball.test.json"]["per_match"])


def test_evidence_is_cut_down_to_the_entry():
    _, body = get("/api/entries/high_press/evidence")
    counts = body["files"]["results/tier_b/counts.json"]
    assert counts["counts"] == {"high_press": 119}


def test_results_stay_inside_results():
    assert get("/api/results/through_ball.dev.json")[0] == 200
    assert get("/api/results/../corpus/sources/idsse_2025.json")[0] == 404


def test_sources():
    _, body = get("/api/sources")
    assert body["count"] >= 1
    assert get("/api/sources/idsse_2025")[0] == 200


def test_wrong_method_and_missing_path():
    assert api.handle("POST", "/api/entries")[0] == 405
    assert get("/api/nothing")[0] == 404


def test_over_http():
    server = api.ThreadingHTTPServer(("127.0.0.1", 0), api.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(f"{base}/api/entries/counterpress") as r:
            assert r.status == 200 and json.load(r)["pattern_id"] == "counterpress"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(f"{base}/api/nothing")
        assert e.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
