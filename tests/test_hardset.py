import json

import pytest

from tactibench import api, hardset

HARD = json.loads(hardset.SET_FILE.read_text())
CASES = HARD["cases"]


def write(folder, reviewer, rulings, set_id=HARD["set"]):
    folder.mkdir(exist_ok=True)
    (folder / f"{reviewer.lower()}.json").write_text(json.dumps({"set": set_id, "reviewer": reviewer, "rulings": rulings}))


def test_hard_set_only_holds_disagreements():
    assert len(CASES) == len({c["case"] for c in CASES})
    for c in CASES:
        assert len(set(c["readings"].values())) == 2, c["case"]
        assert c["group"] in hardset.QUESTIONS


def test_nothing_ruled_scores_nothing(tmp_path):
    s = hardset.score(tmp_path / "none")
    assert s["ruled"] == 0 and s["reviewers"] == []
    assert all(g["favoured"] is None for g in s["groups"].values())


def test_majority_decides_and_depends_counts_as_boundary(tmp_path):
    case = CASES[0]
    yes_side = sorted(n for n, says in case["readings"].items() if says)
    write(tmp_path, "A", {case["case"]: {"answer": "yes"}})
    write(tmp_path, "B", {case["case"]: {"answer": "yes"}})
    write(tmp_path, "C", {case["case"]: {"answer": "depends"}})
    g = hardset.score(tmp_path)["groups"][case["group"]]
    assert g["ruled"] == 1 and g["boundary"] == 1 and g["decided"] == 1
    assert g["favoured"] == ", ".join(yes_side)


def test_split_vote_decides_nothing(tmp_path):
    case = CASES[0]
    write(tmp_path, "A", {case["case"]: {"answer": "yes"}})
    write(tmp_path, "B", {case["case"]: {"answer": "no"}})
    g = hardset.score(tmp_path)["groups"][case["group"]]
    assert g["ruled"] == 1 and g["decided"] == 0 and g["favoured"] is None


def test_rulings_for_another_set_are_refused(tmp_path):
    write(tmp_path, "A", {CASES[0]["case"]: {"answer": "yes"}}, set_id="old")
    with pytest.raises(SystemExit):
        hardset.score(tmp_path)


def test_check_rulings():
    good = {"set": HARD["set"], "reviewer": "A", "rulings": {CASES[0]["case"]: {"answer": "depends", "note": "x"}}}
    assert hardset.check_rulings(good, HARD) == []
    assert hardset.check_rulings({**good, "set": "old"}, HARD)
    assert hardset.check_rulings({**good, "reviewer": " "}, HARD)
    assert hardset.check_rulings({**good, "rulings": {"made_up": {"answer": "yes"}}}, HARD)
    assert hardset.check_rulings({**good, "rulings": {CASES[0]["case"]: {"answer": "maybe"}}}, HARD)
    assert hardset.check_rulings([], HARD) == ["send a JSON object"]


@pytest.fixture
def rulings_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(hardset, "RULINGS", tmp_path / "rulings")
    monkeypatch.setattr(api, "refresh_reports", lambda: None)
    return tmp_path / "rulings"


def test_api_saves_and_scores_rulings(rulings_dir):
    body = {"set": HARD["set"], "reviewer": "Khush G", "rulings": {CASES[0]["case"]: {"answer": "yes", "note": " ok "}}}
    status, reply = api.handle("POST", "/api/hardset/rulings", body)
    assert status == 201 and reply["ruled"] == 1
    saved = json.loads((rulings_dir / "khush_g.json").read_text())
    assert saved["rulings"][CASES[0]["case"]] == {"answer": "yes", "note": "ok"}
    assert api.handle("GET", "/api/hardset/rulings")[1]["reviewers"] == ["Khush G"]
    assert api.handle("GET", "/api/hardset/rulings/khush_g")[1]["reviewer"] == "Khush G"


def test_api_refuses_bad_rulings(rulings_dir):
    stale = {"set": "old", "reviewer": "A", "rulings": {CASES[0]["case"]: {"answer": "yes"}}}
    assert api.handle("POST", "/api/hardset/rulings", stale)[0] == 409
    wrong = {"set": HARD["set"], "reviewer": "A", "rulings": {CASES[0]["case"]: {"answer": "maybe"}}}
    assert api.handle("POST", "/api/hardset/rulings", wrong)[0] == 400
    assert not rulings_dir.exists()


def test_api_hard_set_and_missing_case():
    status, body = api.handle("GET", "/api/hardset")
    assert status == 200 and body["set"] == HARD["set"]
    assert api.handle("GET", "/api/hardset/cases/nope/scene")[0] == 404
