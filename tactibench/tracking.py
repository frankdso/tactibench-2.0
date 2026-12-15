"""IDSSE tracking (Bassek et al. 2025, CC BY 4.0), loaded into plain arrays.

Pitch is 105 x 68 metres with the origin in a corner, the home team always
attacks towards x = 105, 5 frames a second. Parsed matches are cached as .npz.
"""

from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
IDSSE = ROOT / "data" / "idsse"
CACHE = ROOT / "data" / "tracking"
HZ = 5
LENGTH, WIDTH = 105.0, 68.0

MATCHES = {
    "J03WMX": "000001",  # 1. FC Köln v FC Bayern München
    "J03WN1": "000001",  # VfL Bochum v Bayer 04 Leverkusen
    "J03WOH": "000002",  # Fortuna Düsseldorf v SSV Jahn Regensburg
    "J03WOY": "000002",  # Fortuna Düsseldorf v F.C. Hansa Rostock
    "J03WPY": "000002",  # Fortuna Düsseldorf v 1. FC Nürnberg
    "J03WQQ": "000002",  # Fortuna Düsseldorf v FC St. Pauli
    "J03WR9": "000002",  # Fortuna Düsseldorf v 1. FC Kaiserslautern
}


def idsse_file(match, kind):
    name = {"meta": "02_01_matchinformation", "events": "03_02_events_raw", "tracking": "04_03_positions_raw_observed"}[kind]
    return IDSSE / f"DFL_{name}_DFL-COM-{MATCHES[match]}_DFL-MAT-{match}.xml"


def parse(match):
    from kloppy import sportec
    from kloppy.domain import Orientation

    data = sportec.load_tracking(
        raw_data=str(idsse_file(match, "tracking")),
        meta_data=str(idsse_file(match, "meta")),
        sample_rate=HZ / 25,
        coordinates="kloppy",
    ).transform(to_orientation=Orientation.STATIC_HOME_AWAY)

    home_team, away_team = data.metadata.teams
    sides = {}
    for side, team in (("home", home_team), ("away", away_team)):
        players = list(team.players)
        sides[side] = (players, {p: i for i, p in enumerate(players)})

    n = len(data.frames)
    out = {
        "t": np.zeros(n), "period": np.zeros(n, int), "ball": np.full((n, 2), np.nan),
        "alive": np.zeros(n, bool), "holder": np.zeros(n, int),
    }
    for side, (players, _) in sides.items():
        out[side] = np.full((n, len(players), 2), np.nan)
        out[f"{side}_keeper"] = np.array([is_keeper(p) for p in players])

    for i, frame in enumerate(data.frames):
        out["t"][i] = frame.timestamp.total_seconds()
        out["period"][i] = frame.period.id
        if frame.ball_coordinates is not None:
            out["ball"][i] = frame.ball_coordinates.x * LENGTH, frame.ball_coordinates.y * WIDTH
        out["alive"][i] = frame.ball_state is not None and frame.ball_state.value == "alive"
        if frame.ball_owning_team is not None:
            out["holder"][i] = 1 if frame.ball_owning_team == home_team else -1
        for player, pdata in frame.players_data.items():
            side = "home" if player.team == home_team else "away"
            slot = sides[side][1].get(player)
            if slot is not None and pdata.coordinates is not None:
                out[side][i, slot] = pdata.coordinates.x * LENGTH, pdata.coordinates.y * WIDTH

    # kloppy's y runs top to bottom; flip so y grows to the attacking team's left
    for key in ("ball", "home", "away"):
        out[key][..., 1] = WIDTH - out[key][..., 1]
    out["holder"][~out["alive"]] = 0
    out["names"] = np.array([home_team.name, away_team.name])
    return out


def is_keeper(player):
    position = getattr(player, "starting_position", None) or getattr(player, "position", None)
    text = str(position).lower() if position is not None else ""
    return "goalkeeper" in text or text in ("gk", "tw")


def load(match):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"idsse_{match}.npz"
    if not path.exists():
        np.savez_compressed(path, **parse(match))
    return dict(np.load(path))


class View:
    """One team's frame: 'us' attacks towards x = 105."""

    def __init__(self, match, side):
        other = "away" if side == "home" else "home"
        flip = side == "away"

        def turn(points):
            if not flip:
                return points
            return np.stack([LENGTH - points[..., 0], WIDTH - points[..., 1]], axis=-1)

        self.side = side
        self.team = str(match["names"][0 if side == "home" else 1])
        self.t, self.period = match["t"], match["period"]
        self.ball = turn(match["ball"])
        self.us, self.opp = turn(match[side]), turn(match[other])
        self.outfield = self.us.copy()
        self.outfield[:, match[f"{side}_keeper"]] = np.nan
        self.opp_outfield = self.opp.copy()
        self.opp_outfield[:, match[f"{other}_keeper"]] = np.nan
        self.holder = match["holder"] * (1 if side == "home" else -1)
