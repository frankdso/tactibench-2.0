# Tier B review tooling (work in progress, not part of release v0.3.2)

- `score_labels.py`: rebuilds the reviewer-agreement table and Cohen's kappa from two viewer exports.
  `python3 score_labels.py khush.json francis.json`
- `extend.py`: draws 22 extra clips (16 hits, 6 near-misses, seed 2027) that do not overlap the original
  98-clip sample (seed 2026, fingerprint 183f310090df). It needs the pre-release sampler, so run it from a
  checkout of commit 8444793 with the IDSSE data in `data/idsse/`.
- `extension_clips.json`: playback data for clips c099-c120 (fingerprint a8e7e4415302). It contains no
  hit/near-miss labels, so reviewers stay blind. The answer key is kept out of the repo until labelling is done.
- `TODO.md`: remaining steps for the review and the paper.

Positions derive from the IDSSE dataset (Bassek et al. 2025, Scientific Data 12:195), CC BY 4.0.
