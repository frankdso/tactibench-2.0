/* Generated from schema/entry.schema.json. Run: python -m tactibench schema && pnpm gen:types */

export type SchemaVersion = "2.0";
export type PatternId = string;
export type Title = string;
export type Family = "pressing" | "transition" | "passing_combination" | "spatial_run" | "other";
export type Text = string;
/**
 * @minItems 1
 */
export type Citations = [Citation, ...Citation[]];
export type SourceId = string;
export type Locator = string;
export type Quote = string | null;
/**
 * @minItems 1
 */
export type Participants = [Participant, ...Participant[]];
export type Name = string;
export type Team = "us" | "opponent" | "either";
export type Cardinality = string;
export type Description = string;
export type CoordinateConvention = "statsbomb_120x80" | "metres_105x68";
export type Duration = number;
export type Clock = "game_clock" | "wall_clock";
export type Anchor = string;
export type Name1 = string;
export type Comparator = "lt" | "lte" | "gt" | "gte" | "eq";
export type Value = number;
export type Unit = "seconds" | "metres" | "sb_units" | "count" | "degrees" | "fraction" | "m_per_s";
export type Thresholds = Threshold[];
/**
 * @minItems 3
 */
export type Phrasings = [Phrasing, Phrasing, Phrasing, ...Phrasing[]];
export type Text1 = string;
export type SourceRegister = "provider_spec" | "coaching" | "academic" | "broadcast" | "analyst";
export type Origin = ("cited" | "written") | null;
export type CheckedBy = string;
export type SameMeaning = boolean;
export type Notes = string | null;
export type Caption = string;
/**
 * @minItems 1
 */
export type Markers = [Marker, ...Marker[]];
export type MarkerId = string;
export type Team1 = "us" | "opponent" | "ball";
export type X = number;
export type Y = number;
export type Number = number | null;
export type Participant1 = string | null;
export type Label = string | null;
export type ArrowId = string;
export type Kind = "movement" | "pass";
export type MarkerId1 = string | null;
export type Order = number;
export type Arrows = Arrow[];
export type ZoneId = string;
export type Label1 = string;
/**
 * @minItems 3
 */
export type Polygon = [Point, Point, Point, ...Point[]];
export type Zones = Zone[];
export type Pitchql = string;
export type PitchqlVersion = string;
/**
 * @minItems 1
 */
export type Steps = [Step, ...Step[]];
export type Name2 = string;
export type Source = "event" | "tracking" | "derived";
export type Conditions = string[];
export type Returns = string;
export type Status = "executed" | "specification_reviewed" | "unresolved_syntax";
export type Evaluator = string | null;
export type OpenQuestions = string[];
export type Tier = "A" | "B" | "C";
export type Availability = "provider_labels" | "events" | "tracking" | "none";
export type Datasets = string[];
export type Competitions = string[];
export type ProviderFlag = string | null;
export type Split = string;
export type Matches = number;
export type Precision = number;
export type Recall = number;
export type F1 = number;
export type ResultsFile = string | null;
export type Results = Result[];
export type Dataset = string;
export type Matches1 = number;
export type HitsFound = number;
export type ReviewMatches = string[];
export type HitsSampled = number;
export type NearMissesSampled = number;
export type SampleFile = string;
export type Raters = string[];
export type Precision1 = number | null;
export type Kappa = number | null;
export type ReportFile = string | null;
export type Other = string;
export type Split1 = string;
export type Matches2 = number;
export type Unit1 = string;
export type Pool = number;
export type Count = number;
export type OtherCount = number;
export type Both = number;
export type Jaccard = number | null;
export type Kappa1 = number | null;
export type ResultsFile1 = string | null;
export type Overlaps = Overlap[];
export type Split2 = string;
export type Matches3 = number;
export type Count1 = number;
export type Unit2 = string;
export type ResultsFile2 = string | null;
export type Notes1 = string | null;
export type Status1 = "draft" | "in_review" | "reviewed" | "frozen";
export type Reviewers = string[];
export type Notes2 = string | null;
export type ConflictsWith = string[];
export type Related = string[];

export interface Entry {
  schema_version?: SchemaVersion;
  pattern_id: PatternId;
  title: Title;
  family: Family;
  definition: Definition;
  phrasings: Phrasings;
  sketch: Sketch;
  query: Query;
  evidence: Evidence;
  review?: Review;
  conflicts_with?: ConflictsWith;
  related?: Related;
}
export interface Definition {
  text: Text;
  citations: Citations;
  participants: Participants;
  coordinate_convention: CoordinateConvention;
  time_window?: TimeWindow | null;
  thresholds?: Thresholds;
}
export interface Citation {
  source_id: SourceId;
  locator: Locator;
  quote?: Quote;
}
export interface Participant {
  name: Name;
  team: Team;
  cardinality: Cardinality;
  description: Description;
}
export interface TimeWindow {
  duration: Duration;
  clock: Clock;
  anchor: Anchor;
}
export interface Threshold {
  name: Name1;
  comparator: Comparator;
  value: Value;
  unit: Unit;
}
export interface Phrasing {
  text: Text1;
  source_register: SourceRegister;
  origin?: Origin;
  citation?: Citation | null;
  audit?: Audit | null;
}
export interface Audit {
  checked_by: CheckedBy;
  same_meaning: SameMeaning;
  notes?: Notes;
}
export interface Sketch {
  caption: Caption;
  markers: Markers;
  arrows?: Arrows;
  zones?: Zones;
}
export interface Marker {
  marker_id: MarkerId;
  team: Team1;
  at: Point;
  number?: Number;
  participant?: Participant1;
  label?: Label;
}
export interface Point {
  x: X;
  y: Y;
}
export interface Arrow {
  arrow_id: ArrowId;
  kind: Kind;
  from: Point;
  to: Point;
  marker_id?: MarkerId1;
  order?: Order;
}
export interface Zone {
  zone_id: ZoneId;
  label: Label1;
  polygon: Polygon;
}
export interface Query {
  pitchql: Pitchql;
  pitchql_version: PitchqlVersion;
  logic: Logic;
  status: Status;
  evaluator?: Evaluator;
  open_questions?: OpenQuestions;
}
/**
 * The query as data. PitchQL text can change; this shouldn't need to.
 */
export interface Logic {
  steps: Steps;
  conditions?: Conditions;
  returns: Returns;
}
export interface Step {
  name: Name2;
  source: Source;
  match?: Match;
}
export interface Match {
  [k: string]: string | number | boolean | string[];
}
export interface Evidence {
  tier: Tier;
  availability: Availability;
  datasets?: Datasets;
  competitions?: Competitions;
  provider_flag?: ProviderFlag;
  results?: Results;
  verification?: Verification | null;
  overlaps?: Overlaps;
  hits?: Hits | null;
  notes?: Notes1;
}
export interface Result {
  split: Split;
  matches: Matches;
  precision: Precision;
  recall: Recall;
  f1: F1;
  results_file?: ResultsFile;
}
export interface Verification {
  dataset: Dataset;
  matches: Matches1;
  hits_found: HitsFound;
  review_matches?: ReviewMatches;
  hits_sampled: HitsSampled;
  near_misses_sampled: NearMissesSampled;
  sample_file: SampleFile;
  raters?: Raters;
  precision?: Precision1;
  kappa?: Kappa;
  report_file?: ReportFile;
}
/**
 * How often this definition and a rival one pick the same items on the same matches (Tier C).
 */
export interface Overlap {
  other: Other;
  split: Split1;
  matches: Matches2;
  unit: Unit1;
  pool: Pool;
  count: Count;
  other_count: OtherCount;
  both: Both;
  jaccard?: Jaccard;
  kappa?: Kappa1;
  results_file?: ResultsFile1;
}
/**
 * How often an event rule fires, before anyone has checked the hits.
 */
export interface Hits {
  split: Split2;
  matches: Matches3;
  count: Count1;
  unit: Unit2;
  results_file?: ResultsFile2;
}
export interface Review {
  status?: Status1;
  reviewers?: Reviewers;
  notes?: Notes2;
}
