"""Rebuild the reviewer-agreement table from two viewer exports.

usage: python3 score_labels.py A.json B.json [--latex]
Each export is {"sample": <fingerprint>, "rater": <name>, "labels": {"c001": "yes"|"no"|"unsure", ...}}.
Only clips labelled by both reviewers under the same fingerprint are counted.
`python3 score_labels.py --selftest` checks the arithmetic on a hand-made table (not data).
"""
import json, math, sys

CLASSES = ["yes", "no", "unsure"]

def table(a, b):
    ids = sorted(set(a) & set(b))
    t = [[0] * 3 for _ in CLASSES]
    for c in ids:
        t[CLASSES.index(a[c])][CLASSES.index(b[c])] += 1
    return t, len(ids)

def kappa(t):
    k = len(t); n = sum(map(sum, t))
    po = sum(t[i][i] for i in range(k)) / n
    r = [sum(x) for x in t]; c = [sum(t[i][j] for i in range(k)) for j in range(k)]
    pe = sum(r[i] * c[i] for i in range(k)) / n ** 2
    kap = (po - pe) / (1 - pe); se = math.sqrt(po * (1 - po) / (n * (1 - pe) ** 2))
    return n, po, kap, kap - 1.96 * se, kap + 1.96 * se

def report(t, n_clips):
    n, po, k, lo, hi = kappa(t)
    yn = [row[:2] for row in t[:2]]
    n2, po2, k2, lo2, hi2 = kappa(yn)
    print("clips labelled by both:", n_clips)
    print("A\\B   yes  no  unsure  total")
    for name, row in zip(CLASSES, t):
        print(f"{name:7}", *[f"{x:4}" for x in row], f"{sum(row):5}")
    print("total  ", *[f"{sum(t[i][j] for i in range(3)):4}" for j in range(3)], f"{n:5}")
    print(f"raw agreement {po:.3f}; kappa(3 classes) {k:.3f} [{lo:.2f}, {hi:.2f}]")
    print(f"yes/no only: n={n2}, agreement {po2:.3f}; kappa {k2:.3f} [{lo2:.2f}, {hi2:.2f}]")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        report([[60, 7, 3], [5, 16, 2], [2, 1, 4]], 100); sys.exit()
    A, B = (json.load(open(p)) for p in sys.argv[1:3])
    if A["sample"] != B["sample"]:
        sys.exit(f"different samples: {A['sample']} vs {B['sample']}")
    t, n = table(A["labels"], B["labels"]); report(t, n)
