/* Generated from src/data/entry.schema.json by 'pnpm gen:types'. Do not edit by hand: change the schema and regenerate. */

export type SchemaVersion = string;
export type PatternId = string;
/**
 * Top-level grouping of tactical patterns.
 *
 * Candidate families named in the P3-c proposal. Entries in the same family
 * are grouped before evaluation splits so near-duplicate variants cannot leak
 * across the split boundary.
 */
export type Family = "pressing" | "transition" | "passing_combination" | "spatial_run";
export type Title = string;
/**
 * Precise operational wording. Prose, but it must be mechanically checkable: every threshold it mentions appears in 'thresholds', every role it mentions appears in 'participants'.
 */
export type Text = string;
/**
 * @minItems 1
 */
export type Citations = [Citation, ...Citation[]];
export type SourceId = string;
/**
 * Where in the source: page, section, or video timestamp.
 */
export type Locator = string | null;
/**
 * The sourced wording the definition is derived from. Keeping it inline lets a reviewer audit the definition without reopening the source.
 */
export type Quote = string | null;
/**
 * @minItems 1
 */
export type Participants = [ParticipantVar, ...ParticipantVar[]];
export type Name = string;
/**
 * Which side a participant variable belongs to.
 *
 * Deliberately relative rather than named: a pattern is authored once and
 * applies to whichever team is the subject of the query.
 */
export type TeamRole = "us" | "opponent" | "either";
/**
 * How many players fill this role: '1', '1+', '>=3', '<=2'.
 */
export type Cardinality = string;
export type Description = string;
/**
 * Pitch coordinate system a definition's thresholds are expressed in.
 *
 * Thresholds in metres mean nothing without this: StatsBomb's 120x80 grid is
 * in yards-ish units, Metrica ships normalised 0-1, IDSSE ships metres.
 */
export type CoordinateConvention =
  "statsbomb_120x80" | "opta_100x100" | "metrica_normalised" | "idsse_metres" | "pitch_metres_105x68";
export type Duration = number;
/**
 * Unit of a named threshold. Checked against the comparator's dimension.
 */
export type Unit = "seconds" | "metres" | "metres_per_second" | "count" | "degrees" | "fraction";
/**
 * Which clock a time window is measured on.
 *
 * The program document calls this out as one of the three latent ambiguities a
 * compiler must surface rather than guess, so the corpus states it explicitly
 * on every entry that has a time window.
 */
export type ClockKind = "game_clock" | "wall_clock";
/**
 * What t=0 is, in words, e.g. 'the opponent's open-play turnover'.
 */
export type Anchor = string;
export type Name1 = string;
/**
 * Direction of a threshold test.
 */
export type Comparator = "lt" | "lte" | "gt" | "gte" | "eq";
export type Value = number;
/**
 * Unit of a named threshold. Checked against the comparator's dimension.
 */
export type Unit1 = "seconds" | "metres" | "metres_per_second" | "count" | "degrees" | "fraction";
export type Thresholds = Threshold[];
/**
 * @minItems 3
 */
export type Phrasings = [Phrasing, Phrasing, Phrasing, ...Phrasing[]];
export type Text1 = string;
/**
 * How formal a natural-language phrasing is.
 *
 * Carried on a phrasing as ``source_register``: for a cited phrasing, the kind
 * of source it came from; for an authored one, the register it imitates.
 *
 * An entry needs phrasings from more than one register, otherwise its three
 * phrasings are the same sentence reworded and give no paraphrase diversity.
 */
export type Register = "provider_spec" | "coaching_education" | "academic" | "broadcast_transcript";
/**
 * True when we wrote this phrasing rather than found it. Authored phrasings are usable as query inputs but are not provenance.
 */
export type Authored = boolean;
/**
 * @minItems 1
 */
export type Markers = [PlayerMarker, ...PlayerMarker[]];
export type MarkerId = string;
/**
 * What a sketch marker represents.
 */
export type MarkerTeam = "us" | "opponent" | "ball";
export type X = number;
export type Y = number;
/**
 * Shirt number drawn on the token. Presentational only: it makes a crowded sketch readable and lets a reviewer refer to 'the 6'. It identifies a token within this sketch, never a real player, and nothing in the definition or query may depend on it.
 */
export type Number = number | null;
/**
 * Participant variable this marker instantiates. Links the sketch to the definition so the two cannot drift apart.
 */
export type Participant = string | null;
export type Label = string | null;
export type ArrowId = string;
/**
 * Sketch arrow vocabulary.
 *
 * Held to exactly the two kinds the program document specifies, so that a
 * sketch stays mechanically interpretable instead of becoming freehand art.
 */
export type ArrowKind = "movement" | "pass";
/**
 * Marker this arrow belongs to.
 */
export type MarkerId1 = string | null;
/**
 * Sequence position, when the pattern is ordered in time.
 */
export type Order = number | null;
export type Arrows = Arrow[];
export type ZoneId = string;
export type Label1 = string;
/**
 * @minItems 3
 */
export type Polygon = [Point, Point, Point, ...Point[]];
export type Zones = Zone[];
export type Caption = string | null;
export type Pitchql = string;
/**
 * Version of the PitchQL subset this was authored against. The language is under active design in P3-a1, so an unversioned query is not reproducible.
 */
export type PitchqlVersion = string;
/**
 * Execution standing of an entry's gold query.
 *
 * EXECUTED: run through a PitchQL implementation or a labelled reference
 *     evaluator, with results retained.
 * SPECIFICATION_REVIEWED: syntactically reviewed against the frozen
 *     definition but never run. Retained, never scored alongside executed
 *     entries.
 * UNRESOLVED_SYNTAX: depends on PitchQL syntax still open with the
 *     language-design owner.
 */
export type QueryStatus = "executed" | "specification_reviewed" | "unresolved_syntax";
/**
 * Reference evaluator that ran this query, when no compiler was available. Named so that handwritten evaluators are never mistaken for a PitchQL implementation.
 */
export type Evaluator = string | null;
/**
 * Syntax or semantics still unresolved with the language-design owner. Required to be non-empty when status is unresolved_syntax.
 */
export type OpenQuestions = string[];
/**
 * Tiered evidence scheme from the proposal.
 *
 * TIER_A: reference rule is run on raw provider primitives and compared
 *     against a provider flag. Measures specification conformance only.
 * TIER_B: gold query is executed on open tracking and sampled retrieved cases
 *     plus near-misses are reviewed by humans against a frozen rubric.
 * TIER_C: contested definition held in an independently reviewed hard set,
 *     with competing interpretations preserved.
 */
export type EvidenceTier = "A" | "B" | "C";
/**
 * What evidence actually exists for this entry, as opposed to what we want.
 *
 * Reported honestly in the coverage matrix. ``NONE`` is a legitimate value:
 * the proposal commits to publishing coverage rather than implying every
 * pattern has provider labels.
 */
export type EvidenceAvailability = "provider_labels" | "tracking_only" | "none";
/**
 * Open datasets named in the program document, section 2.2.
 *
 * ``ships_video`` on the registry in ``datasets.py`` records which of these
 * permit true video verification versus 2-D animation only.
 */
export type Dataset =
  "statsbomb_open" | "wyscout" | "metrica" | "skillcorner" | "idsse" | "soccertrack" | "pff_wc2022" | "impect";
export type Datasets = Dataset[];
/**
 * Tier A only: the provider flag our rule must reproduce from raw primitives. The flag is the target, so it must never appear in the rule itself.
 */
export type ProviderFlag = string | null;
export type Notes = string | null;
/**
 * Curation state. Only FROZEN entries enter a public release.
 */
export type ReviewStatus = "draft" | "in_review" | "reviewed" | "frozen";
export type Reviewers = string[];
export type RubricVersion = string | null;
export type WindowsReviewed = number | null;
export type Disagreements = number | null;
export type ResolutionNotes = string | null;
/**
 * Entries defining the same concept incompatibly. The proposal keeps competing definitions as distinct linked entries rather than reconciling them.
 */
export type ConflictsWith = string[];
/**
 * Near neighbours. Grouped before evaluation splits so variants of one pattern cannot straddle the split.
 */
export type Related = string[];

/**
 * One tactical pattern. Stored as ``corpus/entries/<pattern_id>.json``.
 */
export interface TactiBenchEntry {
  schema_version: SchemaVersion;
  pattern_id: PatternId;
  family: Family;
  title: Title;
  definition: Definition;
  phrasings: Phrasings;
  sketch: Scene;
  query: GoldQuery;
  evidence: Evidence;
  review: Review;
  conflicts_with?: ConflictsWith;
  related?: Related;
}
/**
 * The frozen operational definition a reviewer audits paraphrases against.
 */
export interface Definition {
  text: Text;
  citations: Citations;
  participants: Participants;
  coordinate_convention: CoordinateConvention;
  time_window?: TimeWindow | null;
  thresholds?: Thresholds;
}
/**
 * A pointer from somewhere inside an entry to a registered source.
 */
export interface Citation {
  source_id: SourceId;
  locator?: Locator;
  quote?: Quote;
}
/**
 * A role a definition quantifies over, e.g. 'the pressing player'.
 *
 * ``team`` is relative rather than a club name so one authored pattern applies
 * to whichever side is the subject of the query.
 */
export interface ParticipantVar {
  name: Name;
  team: TeamRole;
  cardinality: Cardinality;
  description: Description;
}
/**
 * A bounded interval a pattern must complete within.
 *
 * ``clock`` is mandatory. 'Within eight seconds' is underdetermined until you
 * say whether the eight seconds are game clock or wall clock, and the program
 * document names that as an ambiguity the corpus must not leave implicit.
 */
export interface TimeWindow {
  duration: Duration;
  unit?: Unit;
  clock: ClockKind;
  anchor: Anchor;
}
/**
 * One named numeric boundary in a definition.
 *
 * Named so that a paraphrase can be checked for preserving it. The proposal
 * requires paraphrases to preserve thresholds rather than silently introduce
 * new meanings, which is only auditable if each threshold has a name.
 */
export interface Threshold {
  name: Name1;
  comparator: Comparator;
  value: Value;
  unit: Unit1;
}
/**
 * One way a human states this pattern in English.
 */
export interface Phrasing {
  text: Text1;
  source_register: Register;
  /**
   * Omitted only for phrasings we wrote ourselves, which must be marked 'authored' so they are never counted as source evidence.
   */
  citation?: Citation | null;
  authored?: Authored;
}
/**
 * Editable sketch data. The SVG shipped in the release is rendered from
 * this, not drawn by hand, so the picture and the data cannot disagree.
 */
export interface Scene {
  markers: Markers;
  arrows?: Arrows;
  zones?: Zones;
  caption?: Caption;
}
export interface PlayerMarker {
  marker_id: MarkerId;
  team: MarkerTeam;
  at: Point;
  number?: Number;
  participant?: Participant;
  label?: Label;
}
/**
 * Normalised pitch coordinate. (0,0) is the defending-left corner of the
 * team in possession; (1,1) the attacking-right corner.
 */
export interface Point {
  x: X;
  y: Y;
}
export interface Arrow {
  arrow_id: ArrowId;
  kind: ArrowKind;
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
/**
 * The reference PitchQL query for this entry.
 */
export interface GoldQuery {
  pitchql: Pitchql;
  pitchql_version: PitchqlVersion;
  status: QueryStatus;
  evaluator?: Evaluator;
  open_questions?: OpenQuestions;
}
/**
 * What backs this entry, and what that evidence can and cannot support.
 */
export interface Evidence {
  tier: EvidenceTier;
  availability: EvidenceAvailability;
  datasets?: Datasets;
  provider_flag?: ProviderFlag;
  notes?: Notes;
}
/**
 * Curation state and, for reviewed entries, the agreement behind it.
 */
export interface Review {
  status: ReviewStatus;
  reviewers?: Reviewers;
  rubric_version?: RubricVersion;
  windows_reviewed?: WindowsReviewed;
  disagreements?: Disagreements;
  resolution_notes?: ResolutionNotes;
}
