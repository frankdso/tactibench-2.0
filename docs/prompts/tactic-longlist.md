# Prompt: a longlist of 120 football tactical patterns

You are helping two university students build **TactiBench**, a public benchmark of football (soccer) tactical patterns. Your job is to produce a **longlist of 120 candidate patterns**. The students will pick the best 40 from it, so quality and honest feasibility notes matter more than polish.

Read this whole brief before starting.

---

## 1. What TactiBench is

Analysts describe tactics in sentences ("we lose the ball and win it back within five seconds"). A research lab is designing a query language, **PitchQL**, that turns such sentences into precise queries over match data. TactiBench is the **answer key** for that work: a set of tactics, each written down so precisely that a machine could search for it.

Each pattern that makes the final 40 becomes one benchmark entry with:

- an **operational definition** with explicit thresholds, participants, pitch zones and a time window (e.g. "pressure by the team that lost the ball, within 5 s of game clock after an open-play turnover");
- **source citations** for that definition;
- **at least three natural-language phrasings** of the same idea, in different registers: provider spec, coaching language, broadcast commentary;
- a **sketch**: players, movement and pass arrows, and zones on a pitch diagram;
- a **gold query**: the definition written as a precise pattern over events and/or tracking positions;
- an **evidence tier** (see section 3).

The benchmark is built **only from written sources** (provider specifications, coaching-education material, academic papers, tactical-analysis writing and transcripts). There is no access to coaches.

## 2. The data a pattern can be checked against

A pattern is only useful if it can be expressed over data that actually exists. There are two kinds of data.

**Event data: StatsBomb open data** (https://github.com/statsbomb/open-data and its specification documents). This is a log of on-ball actions. Each event has a type, timestamp, x/y location on a 120×80 pitch, player, team, possession number and type-specific attributes.
- **Event types:** Pass, Carry, Ball Receipt, Pressure, Ball Recovery, Duel, Interception, Clearance, Block, Dribble, Dribbled Past, Shot, Foul Committed, Foul Won, 50/50, Dispossessed, Miscontrol, Goal Keeper, Shield, and others.
- **Useful attributes:** pass height (ground/low/high), pass end location, pass type (corner, free kick, throw-in, goal kick, kick-off), pass technique (through ball, inswinging, outswinging, straight), and the flags `pass.cross`, `pass.cut_back`, `pass.switch`, `pass.shot_assist`, `pass.goal_assist`. Also `under_pressure`, `counterpress`, `play_pattern` (Regular Play, From Counter, From Corner, From Free Kick, From Throw In, From Goal Kick, From Keeper, From Kick Off, Other), `shot.first_time` and shot freeze frames.
- **Data version:** `counterpress` and pass `technique` only exist in matches with **data_version 1.1.0**. The students have confirmed that FIFA World Cup 2022 (64 matches) and UEFA Euro 2020 (51 matches) are 1.1.0. Check the specification yourself before relying on any other field. If you are unsure a field exists, say so instead of guessing.
- **StatsBomb 360:** some matches add freeze frames, i.e. snapshots of visible player positions at each event.

**Tracking data:** x/y positions of all 22 players and the ball, many times per second. Open sets include:
- IDSSE: 7 Bundesliga matches, synchronized with official events, positions in metres;
- Metrica Sports sample data: 3 matches, 25 Hz;
- SkillCorner open data: 10 matches, broadcast tracking;
- PFF FC World Cup 2022: 64 matches, available on request.

Tracking supports off-ball concepts: lines, compactness, runs, numbers ahead of the ball, distances between players.

## 3. Evidence tiers (tag each candidate with its likely tier)

- **Tier A, provider labels.** StatsBomb already flags the pattern (e.g. `counterpress`, `pass.cross`, `pass.cut_back`, `pass.switch`, a `play_pattern` value, a pass `technique`). The gold query must rebuild the flag from raw primitives **without reading the flag**, and is scored against it. Only a handful of patterns can be Tier A, so do not stretch this label. Name the exact field.
- **Tier B, tracking or event verification.** No provider label exists, but the pattern can be computed from event and/or tracking data, and humans can verify sampled hits and near-misses by watching a 2-D animation.
- **Tier C, contested.** Credible sources define the term in incompatible ways (e.g. a "cross" judged by where the ball is delivered from vs. by ball trajectory). Each competing definition becomes its own pattern, linked to the others. Contested concepts are valuable: actively look for them.

## 4. Families and balance

Cover these four families, with **at least 22 candidates each**:

1. **Pressing:** counterpressing, pressing traps, pressing triggers (back pass, poor touch, pass to full-back), high press vs. mid-block engagement, cover shadows.
2. **Transitions:** counterattacks, fast breaks, rest defence, defensive recovery runs, regains leading to shots within N seconds.
3. **Passing combinations:** wall pass / one-two, third-man run, switch of play, cutback, cross variants, through ball, line-breaking pass, overlap/underlap combinations, playing out from the back.
4. **Spatial runs:** runs in behind, diagonal runs, decoy and pinning runs, overlaps, underlaps, runs into the half-space, dropping deep, checking to the ball.

You may add up to **30** candidates from other families (build-up shape, defensive block and line height, set pieces, goalkeeper distribution) if they are well defined and checkable. Label the family.

Target tier mix across the 120 (approximate, honesty first):
- every genuine **Tier A** candidate you can find (expect roughly 12–20);
- **15–25 Tier C** candidates, grouped into contested pairs or triples;
- the rest **Tier B**.

## 5. What makes a good candidate

Prefer patterns that:
- have a **crisp, citable definition**, or a clear published operationalisation from a provider spec, coaching-education material (e.g. federation coaching manuals) or an academic paper;
- can be written with **explicit thresholds**: seconds, metres, zones, counts of players, pass directions;
- are **distinct** from the other candidates. Near-duplicates are only acceptable if they are a deliberate contested pair;
- are **recognisable** to analysts and fans, so there is real natural-language variety to collect;
- can be **verified** in available data (section 2).

Reject or flag patterns that:
- depend on intent or quality judgments with no observable proxy ("a clever pass", "good movement");
- need data that does not exist openly (player identities across broadcast cuts, body orientation, communication);
- are pure formations with no event or tracking signature.

## 6. Sources: no fabrication

- Every citation must be a **real, findable source**, with a URL or full bibliographic reference, and a locator (section, page, glossary entry) where possible.
- If you believe a source exists but cannot confirm it, write `needs source` and describe what to look for. **A wrong citation is worse than a missing one.**
- Good source types: the StatsBomb open-data event specification; other providers' public glossaries (Opta/Stats Perform, Wyscout); federation coaching documents (e.g. UEFA, FA, US Soccer, Canada Soccer); peer-reviewed papers on event detection or tactical analysis; reputable tactical-analysis writing.
- Note where sources disagree. That is a Tier C signal.

## 7. Output format

Return two things.

**(a) A CSV block** with exactly these columns, one row per candidate, 120 rows:

```
id,name,family,tier,definition,thresholds,participants,data_needed,provider_field,primary_source,source_locator,contested_with,phrasing_coach,phrasing_broadcast,feasibility,confidence
```

- `id`: snake_case slug, unique (e.g. `counterpress`, `third_man_run`).
- `name`: human title.
- `family`: pressing | transition | passing_combination | spatial_run | other:<name>.
- `tier`: A | B | C.
- `definition`: one or two sentences, operational, with numbers.
- `thresholds`: semicolon-separated `name comparator value unit` (e.g. `press_window <= 5 s; min_players_ahead >= 3 count`). State units explicitly. StatsBomb coordinates are on a 120×80 grid and are **not** metres; say which you mean.
- `participants`: roles and teams (e.g. `presser:us:1+; carrier:opponent:1`).
- `data_needed`: events | events+360 | tracking | events+tracking.
- `provider_field`: the exact StatsBomb field for Tier A (e.g. `pass.cut_back`), else empty.
- `primary_source`: citation or `needs source`.
- `source_locator`: section, page or glossary term.
- `contested_with`: ids of competing definitions, if any.
- `phrasing_coach`, `phrasing_broadcast`: one example sentence each, saying the same thing as the definition without adding or dropping conditions.
- `feasibility`: one line on how it would be computed and what might go wrong.
- `confidence`: high | medium | low, i.e. how sure you are the definition and source are right.

**(b) A short report (under 600 words):**
- counts per family and per tier;
- the contested groups and what each disagreement is about;
- your recommended **top 40** (ids only), chosen for coverage across families, a strong Tier A core, several contested groups and high-confidence sources, with one line on why;
- any StatsBomb fields you were unsure exist, and any assumptions you made.

## 8. Process

1. Read the StatsBomb event specification first, and list every field that could act as a Tier A label.
2. Brainstorm broadly per family, then cut weak or duplicate ideas.
3. Look for disagreements between sources and build the contested groups.
4. Write definitions with explicit numbers. Where sources give none, propose a value and mark it in `feasibility` as "threshold proposed, not sourced".
5. Check the count (120), uniqueness of ids, family minimums and the tier mix before you answer.

Use web search where you can. Be honest about uncertainty throughout: the students will build on this list, and a confident error costs them more than a flagged gap.
