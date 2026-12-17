# TactiBench

TactiBench is our COMP 4900 final project (P3-c) at Carleton. We're Khush Golani and Francis D Souza.

The idea is pretty simple. Football people use the same words for different things. Ask three data providers what a "counterpress" or a "ball recovery" is and you'll get three slightly different answers. So we took 55 patterns and wrote each one down four ways: a precise definition with where it comes from, a few ways a coach, a commentator or an analyst might say it, a sketch on a pitch, and a PitchQL query. When the sources disagree, we don't pick a winner. Each version gets its own entry, which is how 55 patterns turned into 75 entries.

Then, wherever the data let us, we ran them on real matches to see what they actually find. There's no PitchQL compiler yet, so what actually runs is Python we wrote by hand to follow each definition.

You can try it without installing anything at https://tactibench-20.vercel.app.

## How we checked them

Not every tactic can be checked the same way, so each entry sits in one of three tiers.

Tier A is the strongest. StatsBomb already marks some things itself, like through balls and crosses, so for those 8 entries we rebuilt StatsBomb's label from the raw events without letting the rule look at it. Then we scored it with precision and recall on games we kept back while writing the rules: the World Cup 2022 knockouts and Euro 2020. We didn't keep a dated log of when each rule was frozen, so that part you'll have to take on trust, but the code only lets each rule run on those games once. Keep in mind this tells you how closely we follow StatsBomb, not whether StatsBomb is right.

Tier B is for things nobody labels, which is most of tactics. We count how often each of the 43 rules fires. Fifteen of these rules combine documented StatsBomb event fields using the definitions in the new corpus entries. The event rules are counted on the World Cup group stage, and the ones that need every player's position are counted on three games of IDSSE tracking data. These are counts, not scores.

Tier C is where the definitions fight. Of those 24 entries, 13 run so far, and we run the rival versions on the same games to see how much they overlap and agree, using Jaccard and kappa. The other 11 still have open questions about the query. Every version runs on StatsBomb events, though, so when we compare Opta with Wyscout we're really comparing our stand-ins for them, not their own data.

The benchmark card inside the app has all the numbers, along with a list of what TactiBench can't tell you. It's worth a read before you trust anything here.

### Human review checklist

Reviewers can independently compare each restored entry's three phrasings, pitch sketch and gold PitchQL with the cited definition. Record the pattern ID, reviewer, verdict and any mismatched condition. Compare verdicts before resolving disagreements against the source and reference rule. If the review is completed, report the reviewed entry IDs and raw agreement before reconciliation. The current evidence for the restored entries consists of automated checks and development-set event counts.

## Finding your way around

The entries and their sources live in `corpus/` as plain JSON, and `schema/` has the format they all have to match. Everything we've worked out from the data is in `results/`, along with the coverage table, the benchmark card and the validation report. The Python side is in `tactibench/`: that's the checker, the rules, the scoring and a small read-only API. The web app is in `src/`.

## Getting it running

You'll need Python 3.11 or newer, Node 22.9 or newer, and pnpm. Set up the Python side first:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then check that everything is in order:

```bash
python -m tactibench validate
```

That goes through every entry and source and complains if anything is broken or if one of the reports is out of date.

To open the app:

```bash
pnpm install
pnpm dev
```

and go to http://localhost:5173. That's the catalogue, where you can flip through the tactics in 3D or flat, play with the sketch editor, and read the coverage, validation and benchmark card pages. The app carries its own copy of the corpus, so it works fine on its own. If you also start `python -m tactibench serve`, it reads the corpus live from there instead.

## Rerunning the results

If you want to redo the numbers yourself, these are the commands, roughly in the order we ran them:

```bash
python -m tactibench run all --split dev
python -m tactibench count
python -m tactibench track
python -m tactibench compare
python -m tactibench reports
```

`run` scores the Tier A rules on the group stage and downloads StatsBomb's data the first time. The held-out games are protected: `run` won't touch the knockouts or Euro 2020 unless you pass `--final`, and even then it only runs each rule on them once. `count` counts the Tier B event rules, and `track` does the same for the tracking ones. `compare` runs the Tier C rivals side by side. Finally, `reports` rewrites the coverage table, the card and the validation report from whatever is in the corpus now.

When you want to bundle a release, `python -m tactibench release --version 0.2.0` does it, with a checksum for every file. The tests run with `pytest` for the Python side and `pnpm test` for the app.

## The API

If you'd rather get at the data than click around, there's a small read-only API. It's live at https://tactibench-20.vercel.app/api, and you can run your own copy with `python -m tactibench serve` (that one is on http://localhost:8000/api).

Going to `/api` lists everything it can do. The useful bits are `/api/entries` for the whole catalogue (you can filter it, like `/api/entries?tier=A` or `?q=press`), `/api/entries/{id}` for one entry, and `/api/entries/{id}/evidence` for an entry's evidence along with the results files behind it. There's also `/api/sources`, `/api/coverage`, `/api/card`, and `/api/results/...` for any file in `results/`. It only reads. Nothing can be changed through it.

## About the data

None of the match data is in this repo, because we're not allowed to pass it on.

<img src="public/statsbomb-logo.png" alt="StatsBomb" width="220">

All the event data comes from StatsBomb's open data (version 1.1.0). It downloads into `data/statsbomb/` by itself the first time something needs it. It's free for non-commercial use as long as you credit StatsBomb and show their logo, which is why it's here and in the app.

The IDSSE tracking data (Bassek et al. 2025) you'll have to grab yourself from https://doi.org/10.1038/s41597-025-04505-y. Put the raw XML files in `data/idsse/`. You only need it for `track`.

## Licences

Our code is MIT. The entries, sources and results are CC BY 4.0, so use them however you like as long as you credit us. That only covers what we wrote and worked out, though. Quotes still belong to whoever said them, and anything worked out from StatsBomb data still falls under StatsBomb's terms.

## Citing it

If TactiBench is useful to you, please cite it as:

Khush Golani and Francis D Souza. TactiBench: a visual and reproducible benchmark of soccer tactical queries. COMP 4900 project, Carleton University, 2026. https://github.com/frankdso/tactibench-2.0

If you use the tracking counts, please also cite Bassek, Rein, Weber and Memmert (2025), An integrated dataset of spatiotemporal and event data in elite soccer, Scientific Data 12:195.
