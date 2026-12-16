import json
import shutil
from types import SimpleNamespace

import pytest

from tactibench import api, validation
from tactibench.corpus import CORPUS


def t(value, unit):
    return SimpleNamespace(value=value, unit=unit)


@pytest.mark.parametrize("value,unit,text", [
    (10, "seconds", "within 10 seconds"),
    (4, "count", "four or more passes"),
    (0.25, "fraction", "cuts the distance by a quarter"),
    (0.25, "fraction", "no more than 75% as far"),
    (40, "sb_units", "ends inside our own third"),
    (80, "sb_units", "in the final third"),
    (80.4, "sb_units", "at x 80.4 or more"),
])
def test_stated_finds_a_threshold(value, unit, text):
    assert validation.stated(t(value, unit), text)


@pytest.mark.parametrize("value,unit,text", [
    (10, "seconds", "within 100 seconds"),
    (4, "count", "a 4.5 metre gap"),
    (22, "sb_units", "near the box"),
])
def test_stated_misses_what_is_not_there(value, unit, text):
    assert not validation.stated(t(value, unit), text)


def test_report_has_its_sections_and_is_current():
    report = validation.build()
    ids = [s["id"] for s in report["sections"]]
    assert ids[0] == "summary" and "rules" in ids and "hard_set" in ids
    assert not validation.stale()


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    copy = tmp_path / "corpus"
    shutil.copytree(CORPUS, copy)
    monkeypatch.setattr(api, "CORPUS", copy)
    monkeypatch.setattr(api, "refresh_reports", lambda: None)
    return copy


def audit(pid, body):
    return api.handle("POST", f"/api/entries/{pid}/audits", body)


def test_audit_is_written_into_the_entry(corpus):
    raw = json.loads((corpus / "entries/ball_recovery_wyscout.json").read_text())
    text = raw["phrasings"][1]["text"]
    status, body = audit("ball_recovery_wyscout", {"checked_by": "Khush", "audits": [
        {"index": 1, "text": text, "same_meaning": False, "notes": "adds 'in open play'"}]})
    assert status == 201 and body["saved"] == 1
    saved = json.loads((corpus / "entries/ball_recovery_wyscout.json").read_text())
    assert saved["phrasings"][1]["audit"] == {"checked_by": "Khush", "same_meaning": False, "notes": "adds 'in open play'"}
    assert "audit" not in saved["phrasings"][0]


def test_audit_refuses_changed_text_and_bad_input(corpus):
    before = (corpus / "entries/ball_recovery_wyscout.json").read_text()
    assert audit("ball_recovery_wyscout", {"checked_by": "K", "audits": [
        {"index": 0, "text": "something else", "same_meaning": True}]})[0] == 409
    assert audit("ball_recovery_wyscout", {"checked_by": "", "audits": [{"index": 0}]})[0] == 400
    assert audit("ball_recovery_wyscout", {"checked_by": "K", "audits": [{"index": 99}]})[0] == 400
    assert audit("ball_recovery_wyscout", {"checked_by": "K", "audits": [
        {"index": 0, "text": json.loads(before)["phrasings"][0]["text"], "same_meaning": "yes"}]})[0] == 400
    assert audit("not_an_entry", {"checked_by": "K", "audits": [{"index": 0}]})[0] == 404
    assert (corpus / "entries/ball_recovery_wyscout.json").read_text() == before


def run_review(monkeypatch, copy, *argv):
    import tactibench.corpus as corpus_module
    import tactibench.reports as reports
    from tactibench.__main__ import main

    monkeypatch.setattr(corpus_module, "CORPUS", copy)
    monkeypatch.setattr(reports, "refresh", lambda: True)
    monkeypatch.setattr("sys.argv", ["tactibench", "review", *argv])
    with pytest.raises(SystemExit) as done:
        main()
    return done.value.code


def test_review_needs_two_reviewers_and_audits(corpus, monkeypatch):
    path = corpus / "entries/ball_recovery_wyscout.json"
    before = path.read_text()
    assert run_review(monkeypatch, corpus, "ball_recovery_wyscout", "reviewed", "--by", "A") == 1
    assert run_review(monkeypatch, corpus, "ball_recovery_wyscout", "reviewed", "--by", "A", "--by", "B") == 1
    assert path.read_text() == before

    raw = json.loads(before)
    for p in raw["phrasings"]:
        p["audit"] = {"checked_by": "A", "same_meaning": True}
    path.write_text(json.dumps(raw))
    assert run_review(monkeypatch, corpus, "ball_recovery_wyscout", "reviewed", "--by", "A", "--by", "B") == 0
    assert json.loads(path.read_text())["review"] == {**raw["review"], "status": "reviewed", "reviewers": ["A", "B"]}
