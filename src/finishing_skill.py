"""How much real finishing skill is there in one season? (empirical Bayes)

For each shooter, R = goals - xG and V = sum xG(1 - xG). If xG were exact and
nobody could finish, E[R^2] = V. A shooter effect b on the logit scale adds
about b*V to R, so across shooters

    tau^2 = sum(R^2 - V) / sum(V^2)

estimates the variance of real finishing effects. Checked against simulated
seasons where goals are drawn from xG (the null), with split-half reliability
as a second, model-free measure. xG is first recalibrated per shot type and
situation so a league-wide bias doesn't pose as individual spread. Penalties
are excluded.

    python3 finishing_skill.py ../data/processed/shots_2025-26.csv
"""
import csv
import sys
from collections import defaultdict

import numpy as np

SET_PIECE = {"FromCorner", "SetPiece", "FreeKick", "ThrowInSetPiece"}
rng = np.random.default_rng(0)


def logit(p):
    return np.log(p / (1 - p))


def calibrate(p, y, cell):
    """Shift each cell's logits so its xG sums to its goals."""
    q = p.copy()
    for c in np.unique(cell):
        m = cell == c
        lo, hi = -3.0, 3.0
        for _ in range(50):
            d = (lo + hi) / 2
            if (1 / (1 + np.exp(-(logit(p[m]) + d)))).sum() < y[m].sum():
                lo = d
            else:
                hi = d
        q[m] = 1 / (1 + np.exp(-(logit(p[m]) + d)))
    return q


def tau2(q, y, who):
    R = np.bincount(who, y - q)
    V = np.bincount(who, q * (1 - q))
    return ((R ** 2 - V).sum() / (V ** 2).sum()), R, V


def split_half(score, who, min_shots, reps=200):
    """Mean correlation of per-shooter totals between random halves of each shooter's shots."""
    counts = np.bincount(who)
    keep = counts >= min_shots
    rs = []
    for _ in range(reps):
        half = rng.random(len(who)) < 0.5
        a = np.bincount(who[half], score[half], minlength=len(counts))[keep]
        b = np.bincount(who[~half], score[~half], minlength=len(counts))[keep]
        rs.append(np.corrcoef(a, b)[0, 1])
    r = float(np.mean(rs))
    return r, 2 * r / (1 + r), int(keep.sum())  # half-season r, Spearman-Brown full season, shooters


def analyse(label, rows, names):
    p = np.clip(np.array([float(r["xg"]) for r in rows]), 1e-4, 1 - 1e-4)
    y = np.array([int(r["goal"]) for r in rows], float)
    xgot = np.array([float(r["xgot"]) for r in rows])
    cell = np.array([(r["shot_type"] == "Header") * 2 + (r["fm_situation"] in SET_PIECE) for r in rows])
    who = np.array([names[r["shooter"]] for r in rows])
    q = calibrate(p, y, cell)
    t2, R, V = tau2(q, y, who)
    null = []
    for _ in range(1000):
        ys = (rng.random(len(q)) < q).astype(float)
        null.append(tau2(calibrate(q, ys, cell), ys, who)[0])
    null = np.array(null)
    boot = []
    ids = np.unique(who)
    for _ in range(500):
        pick = rng.choice(ids, len(ids))
        boot.append(((R[pick] ** 2 - V[pick]).sum() / (V[pick] ** 2).sum()))
    t2_adj = t2 - null.mean()
    lo, hi = np.percentile(np.array(boot) - null.mean(), [5, 95])
    sh_goals = split_half(y - q, who, 20)
    sh_place = split_half(xgot - p, who, 20)
    print(f"\n== {label}: {len(rows)} shots, {len(ids)} shooters, {y.sum():.0f} goals from {p.sum():.1f} xG ==")
    print(f"tau^2 raw {t2:.4f}, null mean {null.mean():.4f} (null 95th pct {np.percentile(null, 95):.4f}), "
          f"p = {(null >= t2).mean():.3f}")
    tau = np.sqrt(max(t2_adj, 0))
    print(f"skill SD on logit scale: {tau:.3f}  (90% range {np.sqrt(max(lo, 0)):.3f} to {np.sqrt(max(hi, 0)):.3f})"
          f"  -> a 1-SD finisher scores about {100 * (np.exp(tau) - 1):.0f}% more than xG on typical chances")
    print(f"split-half, goals - xG:   half r {sh_goals[0]:+.3f}, full-season reliability {sh_goals[1]:+.3f} ({sh_goals[2]} shooters with 20+ shots)")
    print(f"split-half, xGOT - xG:    half r {sh_place[0]:+.3f}, full-season reliability {sh_place[1]:+.3f}")
    return q, y, who, R, V, tau


def main(path):
    rows = [r for r in csv.DictReader(open(path)) if r["fm_situation"] != "Penalty"]
    names = {n: i for i, n in enumerate(sorted({r["shooter"] for r in rows}))}
    inv = {i: n for n, i in names.items()}
    results = {}
    for label, sub in (("All non-penalty shots", rows),
                       ("Footed", [r for r in rows if r["shot_type"] in ("LeftFoot", "RightFoot")]),
                       ("Headers", [r for r in rows if r["shot_type"] == "Header"])):
        results[label] = analyse(label, sub, names)

    for label in ("All non-penalty shots", "Headers"):
        q, y, who, R, V, tau = results[label]
        if tau == 0:
            print(f"\n{label}: no skill spread detected, so every shooter shrinks to average.")
            continue
        keep = V / (V + 1 / tau ** 2)  # share of the raw surplus a shooter keeps after shrinkage
        n = np.bincount(who)
        xg = np.bincount(who, q)
        print(f"\n{label}: shrinkage. Kept share of raw (goals - xG) by volume: "
              + ", ".join(f"{v:.0f} xG -> {v * 0.85 / (v * 0.85 + 1 / tau ** 2):.0%}" for v in (2, 5, 10, 20)))
        order = np.argsort(-np.abs(R))[:12]
        print(f"  {'shooter':24s} shots   xG  goals   raw   shrunk")
        for j in list(order) + [names[x] for x in ("Casemiro", "Erling Haaland", "Matheus Cunha") if x in names]:
            if j < len(n) and n[j]:
                print(f"  {inv[j]:24s} {n[j]:5d} {xg[j]:5.1f} {np.bincount(who, y)[j]:5.0f} {R[j]:+6.1f} {keep[j] * R[j]:+6.1f}")


if __name__ == "__main__":
    main(sys.argv[1])
