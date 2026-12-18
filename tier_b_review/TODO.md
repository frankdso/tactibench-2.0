# Tier B review: what's left (deadline Dec 18, 11:59 PM)

The paper source is `TactiBench_LaTeX_Sources/TactiBench_Release_v0.3.2.tex`.
A blank review table (`tab:review`) sits at the end of the Tier B subsection.

## 1. Export the labels
- In the viewer, export one file per reviewer (Khush = A, Francis = B).
- Each file looks like `{"sample": "<fingerprint>", "rater": "...", "labels": {"c001": "yes", ...}}`.
- Save them as `tactibench-2.0/results/tier_b/labels/khush.json` and `.../francis.json`.

## 2. Compute the numbers
    python3 finalProject/clip_extension/score_labels.py khush.json francis.json
It prints the 3x3 table, raw agreement, and kappa (with and without Unsure).

## 3. Fill the paper
- Replace every `--` in the table and its footnote with the printed numbers.
- Tier B subsection: replace "The release therefore reports no ... reviewer-agreement statistic"
  and "its unlabelled sample of 98 clips were removed" with a description of the review:
  which clips, how many, who reviewed, the question asked, and that the reviewers are the authors (a pilot).
- "Changes from the proposal": replace "No reviewers labeled them" to match.
- Follow-up section: drop "Neither review has results to report" for Tier B.
- Abstract/conclusion: optionally add one sentence with the agreement and kappa.

## 4. Commit
- Commit `results/tier_b/sample.json` (+ `extension_sample.json` if any extension clips were labelled),
  both label files, and the script output.
- Either tag `v0.3.3` and update the commit/release in the intro, or leave the paper citing v0.3.2
  and note the labels were added after the release.

## If it can't be done in time
Delete the whole block from `% BLANK TABLE` to `\end{table}`. The rest of the paper is consistent without it.
