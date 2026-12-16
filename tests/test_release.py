import json

import pytest

from tactibench import release


def test_release_bundles_with_matching_checksums(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "OUT", tmp_path)
    manifest, folder, zip_path = release.build("9.9.9", allow_dirty=True)
    assert zip_path.exists() and (folder / "manifest.json").exists()
    paths = {f["path"] for f in manifest["files"]}
    assert "LICENSE" in paths and "corpus/LICENSE" in paths
    assert not any(p.startswith(("data/", "public/")) for p in paths)
    assert manifest["counts"]["entries"] == 60
    assert release.check(folder) == []

    first = manifest["files"][0]["path"]
    (folder / first).write_text("tampered")
    assert release.check(folder) == [first]


def test_release_wants_a_proper_version():
    with pytest.raises(SystemExit):
        release.build("latest")
