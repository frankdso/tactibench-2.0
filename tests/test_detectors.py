import pytest

from tactibench.detectors import DETECTORS, NEEDS_FRAMES, in_cross_origin, path_crosses_target
from tactibench.flags import FLAGS, without_labels
from tactibench.statsbomb import DATA, events, freeze_frames

MATCH = 3857254  # a World Cup 2022 group-stage (dev) match
have_data = (DATA / "events" / f"{MATCH}.json").exists()


@pytest.mark.skipif(not have_data, reason="StatsBomb data not downloaded")
@pytest.mark.parametrize("pattern", list(DETECTORS))
def test_detector_never_reads_the_flag(pattern):
    evs = events(MATCH)
    clean = without_labels(evs)
    assert not FLAGS[pattern](clean), "stripping should remove every label"
    extra = [freeze_frames(MATCH)] if pattern in NEEDS_FRAMES else []
    assert DETECTORS[pattern](clean, *extra) == DETECTORS[pattern](evs, *extra)


def test_cross_zones():
    assert in_cross_origin(80, 70)       # zone 1
    assert in_cross_origin(110, 75)      # zone 2
    assert in_cross_origin(118, 52)      # inside the triangle
    assert not in_cross_origin(104, 52)  # outside the triangle
    assert not in_cross_origin(70, 75)   # too deep
    assert path_crosses_target((90, 70), (112, 40))
    assert not path_crosses_target((80, 75), (100, 78))
