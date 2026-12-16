import json
import re
from datetime import date
from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "2.0"

Family = Literal["pressing", "transition", "passing_combination", "spatial_run", "other"]
Team = Literal["us", "opponent", "either"]
Register = Literal["provider_spec", "coaching", "academic", "broadcast", "analyst"]
Origin = Literal["cited", "written"]
Unit = Literal["seconds", "metres", "sb_units", "count", "degrees", "fraction", "m_per_s"]
Comparator = Literal["lt", "lte", "gt", "gte", "eq"]
Convention = Literal["statsbomb_120x80", "metres_105x68"]
QueryStatus = Literal["executed", "specification_reviewed", "unresolved_syntax"]
Tier = Literal["A", "B", "C"]
Availability = Literal["provider_labels", "events", "tracking", "none"]
ReviewStatus = Literal["draft", "in_review", "reviewed", "frozen"]
SourceKind = Literal["provider_spec", "coaching", "academic", "analysis", "internal"]

UNIT_RANGES = {
    "seconds": (0, 600),
    "metres": (0, 125),
    "sb_units": (0, 145),
    "count": (0, 22),
    "degrees": (0, 360),
    "fraction": (0, 1),
    "m_per_s": (0, 40),
}

# which distance unit goes with which coordinate system
DISTANCE_UNIT = {"statsbomb_120x80": "sb_units", "metres_105x68": "metres"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Citation(Strict):
    source_id: str
    locator: str
    quote: Optional[str] = None


class Participant(Strict):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    team: Team
    cardinality: str = Field(pattern=r"^(\d+\+?|>=\d+)$")
    description: str


class Threshold(Strict):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    comparator: Comparator
    value: float
    unit: Unit

    @model_validator(mode="after")
    def in_range(self):
        low, high = UNIT_RANGES[self.unit]
        if not low <= self.value <= high:
            raise ValueError(f"{self.name}: {self.value} {self.unit} is outside {low}-{high}")
        if self.unit == "count" and self.value != int(self.value):
            raise ValueError(f"{self.name}: a count has to be a whole number")
        return self


class TimeWindow(Strict):
    duration: float = Field(gt=0)
    clock: Literal["game_clock", "wall_clock"]
    anchor: str


class Definition(Strict):
    text: str = Field(min_length=20)
    citations: list[Citation] = Field(min_length=1)
    participants: list[Participant] = Field(min_length=1)
    coordinate_convention: Convention
    time_window: Optional[TimeWindow] = None
    thresholds: list[Threshold] = []

    @model_validator(mode="after")
    def check(self):
        names = [p.name for p in self.participants]
        if len(names) != len(set(names)):
            raise ValueError("participant names repeat")
        names = [t.name for t in self.thresholds]
        if len(names) != len(set(names)):
            raise ValueError("threshold names repeat")

        right_unit = DISTANCE_UNIT[self.coordinate_convention]
        for t in self.thresholds:
            if t.unit in DISTANCE_UNIT.values() and t.unit != right_unit:
                raise ValueError(
                    f"{t.name} is in {t.unit} but the coordinates are {self.coordinate_convention}, "
                    f"so distances should be in {right_unit}"
                )
        return self


class Audit(Strict):
    checked_by: str
    same_meaning: bool
    notes: Optional[str] = None


class Phrasing(Strict):
    text: str = Field(min_length=10)
    source_register: Register
    origin: Optional[Origin] = None
    citation: Optional[Citation] = None
    audit: Optional[Audit] = None

    @model_validator(mode="after")
    def check(self):
        if self.origin == "cited" and self.citation is None:
            raise ValueError(f"cited phrasing has no citation: {self.text!r}")
        if self.origin != "cited" and self.citation is not None:
            raise ValueError(f"only cited phrasings get a citation: {self.text!r}")
        return self


class Point(Strict):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class Marker(Strict):
    marker_id: str
    team: Literal["us", "opponent", "ball"]
    at: Point
    number: Optional[int] = None
    participant: Optional[str] = None
    label: Optional[str] = None


class Arrow(Strict):
    arrow_id: str
    kind: Literal["movement", "pass"]
    from_: Point = Field(alias="from")
    to: Point
    marker_id: Optional[str] = None
    order: int = Field(default=1, ge=1)

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Zone(Strict):
    zone_id: str
    label: str
    polygon: list[Point] = Field(min_length=3)


class Sketch(Strict):
    caption: str
    markers: list[Marker] = Field(min_length=1)
    arrows: list[Arrow] = []
    zones: list[Zone] = []

    @model_validator(mode="after")
    def check(self):
        ids = [m.marker_id for m in self.markers] + [a.arrow_id for a in self.arrows] + [z.zone_id for z in self.zones]
        if len(ids) != len(set(ids)):
            raise ValueError("sketch ids repeat")
        if sum(m.team == "ball" for m in self.markers) > 1:
            raise ValueError("more than one ball")

        markers = {m.marker_id: m for m in self.markers}
        for arrow in self.arrows:
            if arrow.marker_id is None:
                continue
            marker = markers.get(arrow.marker_id)
            if marker is None:
                raise ValueError(f"arrow {arrow.arrow_id} points at missing marker {arrow.marker_id}")
            if abs(marker.at.x - arrow.from_.x) > 0.02 or abs(marker.at.y - arrow.from_.y) > 0.02:
                raise ValueError(f"arrow {arrow.arrow_id} doesn't start at {arrow.marker_id}")
        return self


class Step(Strict):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    source: Literal["event", "tracking", "derived"]
    match: dict[str, Union[str, int, float, bool, list[str]]] = {}


class Logic(Strict):
    """The query as data. PitchQL text can change; this shouldn't need to."""

    steps: list[Step] = Field(min_length=1)
    conditions: list[str] = []
    returns: str


class Query(Strict):
    pitchql: str
    pitchql_version: str
    logic: Logic
    status: QueryStatus
    evaluator: Optional[str] = None
    open_questions: list[str] = []

    @model_validator(mode="after")
    def check(self):
        names = [s.name for s in self.logic.steps]
        if len(names) != len(set(names)):
            raise ValueError("query step names repeat")
        if self.status == "executed" and not self.evaluator:
            raise ValueError("an executed query needs an evaluator")
        if self.status == "unresolved_syntax" and not self.open_questions:
            raise ValueError("unresolved_syntax needs at least one open question")
        return self


class Result(Strict):
    split: str
    matches: int = Field(ge=1)
    precision: float = Field(ge=0, le=1)
    recall: float = Field(ge=0, le=1)
    f1: float = Field(ge=0, le=1)
    results_file: Optional[str] = None


class Verification(Strict):
    dataset: str
    matches: int = Field(ge=1)
    hits_found: int = Field(ge=0)
    review_matches: list[str] = []
    hits_sampled: int = Field(ge=0)
    near_misses_sampled: int = Field(ge=0)
    sample_file: str
    raters: list[str] = []
    precision: Optional[float] = Field(default=None, ge=0, le=1)
    kappa: Optional[float] = Field(default=None, ge=-1, le=1)
    report_file: Optional[str] = None


class Hits(Strict):
    """How often an event rule fires, before anyone has checked the hits."""

    split: str
    matches: int = Field(ge=1)
    count: int = Field(ge=0)
    unit: str
    results_file: Optional[str] = None


class Overlap(Strict):
    """How often this definition and a rival one pick the same items on the same matches (Tier C)."""

    other: str
    split: str
    matches: int = Field(ge=1)
    unit: str
    pool: int = Field(ge=0)
    count: int = Field(ge=0)
    other_count: int = Field(ge=0)
    both: int = Field(ge=0)
    jaccard: Optional[float] = Field(default=None, ge=0, le=1)
    kappa: Optional[float] = Field(default=None, ge=-1, le=1)
    results_file: Optional[str] = None


class Evidence(Strict):
    tier: Tier
    availability: Availability
    datasets: list[str] = []
    competitions: list[str] = []
    provider_flag: Optional[str] = None
    results: list[Result] = []
    verification: Optional[Verification] = None
    overlaps: list[Overlap] = []
    hits: Optional[Hits] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def check(self):
        if self.tier == "A":
            if not self.provider_flag:
                raise ValueError("tier A needs the provider_flag it is checked against")
            if self.availability != "provider_labels":
                raise ValueError("tier A means availability is provider_labels")
            if not self.competitions:
                raise ValueError("tier A needs the competitions the flag is taken from")
        if self.tier == "B" and not self.datasets:
            raise ValueError("tier B needs at least one dataset")
        return self


class Review(Strict):
    status: ReviewStatus = "draft"
    reviewers: list[str] = []
    notes: Optional[str] = None


class Entry(Strict):
    schema_version: Literal["2.0"] = SCHEMA_VERSION
    pattern_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    title: str
    family: Family
    definition: Definition
    phrasings: list[Phrasing] = Field(min_length=3)
    sketch: Sketch
    query: Query
    evidence: Evidence
    review: Review = Review()
    conflicts_with: list[str] = []
    related: list[str] = []

    @model_validator(mode="after")
    def check(self):
        problems = []

        texts = [p.text.strip().lower() for p in self.phrasings]
        if len(texts) != len(set(texts)):
            problems.append("two phrasings are the same")
        if len({p.source_register for p in self.phrasings}) < 2:
            problems.append("phrasings need at least 2 different registers")

        roles = {p.name for p in self.definition.participants}
        for m in self.sketch.markers:
            if m.participant and m.participant not in roles:
                problems.append(f"marker {m.marker_id} is linked to unknown participant {m.participant}")

        used = " ".join(self.query.logic.conditions)
        for t in self.definition.thresholds:
            if not re.search(rf"\b{t.name}\b", used):
                problems.append(f"threshold {t.name} isn't used in any query condition")

        flag = self.evidence.provider_flag
        if self.evidence.tier == "A" and flag:
            leak = re.compile(rf"\b{re.escape(flag)}\b", re.IGNORECASE)
            body = re.sub(r"^\s*PATTERN\s+\w+", "", self.query.pitchql)
            if leak.search(body) or leak.search(self.query.logic.model_dump_json()):
                problems.append(f"the query reads the provider flag {flag!r}, which is what it's scored against")

        if self.evidence.tier == "C" and not self.conflicts_with:
            problems.append("tier C needs conflicts_with")
        if self.pattern_id in self.conflicts_with + self.related:
            problems.append("entry links to itself")

        if self.review.status in ("reviewed", "frozen"):
            if not self.review.reviewers:
                problems.append(f"{self.review.status} needs reviewers")
            for i, p in enumerate(self.phrasings, 1):
                if p.origin != "cited" and not (p.audit and p.audit.same_meaning):
                    problems.append(f"phrasing {i} ({p.source_register}) isn't audited as meaning the same as "
                                    f"the definition")
        if self.review.status == "frozen" and self.query.status == "unresolved_syntax":
            problems.append("can't freeze an entry with unresolved query syntax")

        if problems:
            raise ValueError("; ".join(problems))
        return self


class Source(Strict):
    source_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    kind: SourceKind
    title: str
    publisher: str
    url: Optional[str] = None
    accessed: Optional[date] = None
    rights: str

    @model_validator(mode="after")
    def check(self):
        if self.url and not self.accessed:
            raise ValueError("a source with a url needs an accessed date")
        return self


def json_schema():
    return json.dumps(Entry.model_json_schema(by_alias=True), indent=2)
