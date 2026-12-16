import json
import threading
import urllib.error
import urllib.request

import pytest

from tactibench import api, verify

SAMPLE = json.loads((verify.OUT / "sample.json").read_text())
FIRST = SAMPLE["windows"][0]["clip"]


@pytest.fixture(autouse=True)
def labels(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "LABELS", tmp_path / "labels")
    return tmp_path / "labels"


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
    sample = body["files"]["results/tier_b/sample.json"]
    assert sample["windows"] and all(w["pattern"] == "high_press" for w in sample["windows"])


def test_results_stay_inside_results():
    assert get("/api/results/through_ball.dev.json")[0] == 200
    assert get("/api/results/../corpus/sources/idsse_2025.json")[0] == 404


def test_sources():
    _, body = get("/api/sources")
    assert body["count"] >= 1
    assert get("/api/sources/idsse_2025")[0] == 200


def test_review_and_clips():
    status, body = get("/api/review")
    assert status == 200 and body["clips"] == 98 and body["raters"] == []
    _, listed = get("/api/review/clips?kind=near_miss")
    assert listed["count"] == 28 and "ball" not in listed["clips"][0]
    status, one = get(f"/api/review/clips/{FIRST}")
    assert status == 200 and "ball" in one and one["definition"]["title"]


def test_post_labels_then_read_them(labels):
    body = {"sample": SAMPLE["sample"], "rater": "Khush G", "labels": {FIRST: "yes"}}
    status, saved = api.handle("POST", "/api/review/labels", body)
    assert status == 201 and saved["labelled"] == 1
    assert (labels / "khush_g.json").exists()
    _, back = get("/api/review/labels/khush_g")
    assert back["labels"] == {FIRST: "yes"}
    _, review = get("/api/review")
    assert review["raters"] == ["Khush G"]


def test_post_refuses_bad_labels():
    good = {"sample": SAMPLE["sample"], "rater": "A", "labels": {FIRST: "yes"}}
    assert api.handle("POST", "/api/review/labels", {**good, "sample": "old"})[0] == 409
    assert api.handle("POST", "/api/review/labels", {**good, "rater": "  "})[0] == 400
    assert api.handle("POST", "/api/review/labels", {**good, "labels": {"zz99": "yes"}})[0] == 400
    assert api.handle("POST", "/api/review/labels", {**good, "labels": {FIRST: "maybe"}})[0] == 400
    assert api.handle("POST", "/api/review/labels", [1, 2])[0] == 400


def test_wrong_method_and_missing_path():
    assert api.handle("POST", "/api/entries", {})[0] == 405
    assert get("/api/nothing")[0] == 404


def test_over_http():
    server = api.ThreadingHTTPServer(("127.0.0.1", 0), api.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(f"{base}/api/entries/counterpress") as r:
            assert r.status == 200 and json.load(r)["pattern_id"] == "counterpress"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(f"{base}/api/review/labels", data=b"{nope", method="POST"))
        assert e.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
