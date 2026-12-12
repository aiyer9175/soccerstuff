"""Set pieces by team: volume, chance quality and conversion, each team judged against the rest of the league.

Set-piece shots are FotMob's situations FromCorner, SetPiece, FreeKick and
ThrowInSetPiece (every shot, assisted or not; penalties excluded). A team's
expected goals are its xG scaled by the conversion rate of all OTHER teams, so
heavy set-piece teams can't set their own benchmark. Then the same comparison
inside one team, by who delivered the chance.

    python3 team_set_pieces.py ../data/processed/shots_2025-26.csv "Manchester United"
"""
import csv
import sys
from collections import defaultdict

import numpy as np

from xg_assisted import poisson_binomial

SET_PIECE = {"FromCorner", "SetPiece", "FreeKick", "ThrowInSetPiece"}
rng = np.random.default_rng(0)


def odds(ps, goals):
    pmf = poisson_binomial(ps)
    return sum(pmf[goals:]), sum(pmf[:goals + 1])


def one_in(p):
    return f"1 in {1 / p:,.0f}" if p < 0.5 else "-"


def main(path, focus):
    rows = list(csv.DictReader(open(path)))
    sp = [r for r in rows if r["fm_situation"] in SET_PIECE]
    teams = sorted({r["team"] for r in rows})
    by_team = defaultdict(list)
    for r in sp:
        by_team[r["team"]].append((float(r["xg"]), int(r["goal"])))
    G, X = sum(g for t in by_team.values() for _, g in t), sum(x for t in by_team.values() for x, _ in t)
    matches = defaultdict(set)
    for r in rows:
        matches[r["team"]].add(r["fixture"])

    # how commentary's set-piece tag lines up with FotMob's situation on assisted shots
    assisted = [r for r in rows if r["assister"]]
    agree = sum((r["fm_situation"] in SET_PIECE) == (r["set_piece"] == "1") for r in assisted)
    print(f"{len(sp)} set-piece shots, {G} goals from {X:.1f} xG (x{G / X:.2f}); "
          f"commentary tag vs FotMob situation agree on {agree / len(assisted):.0%} of assisted shots")

    out, factors = [], []
    for t in teams:
        shots = by_team[t]
        g, x = sum(s[1] for s in shots), sum(s[0] for s in shots)
        f = (G - g) / (X - x)
        factors.append((f, t))
        ps = [min(0.99, s[0] * f) for s in shots]
        hi, lo = odds(ps, g)
        out.append(dict(team=t, n=len(shots), per_match=len(shots) / len(matches[t]), xg=x, xg_per=x / max(len(shots), 1),
                        goals=g, exp=sum(ps), hi=hi, lo=lo))
    fs = sorted(factors)
    print(f"league factor without each team: {fs[0][0]:.2f} (without {fs[0][1]}) to {fs[-1][0]:.2f} (without {fs[-1][1]})\n")

    print(f"{'team':26s} {'shots':>5s} {'/match':>6s} {'xG':>5s} {'xG/shot':>7s} {'exp':>5s} {'goals':>5s}   odds")
    for o in sorted(out, key=lambda o: o["goals"] - o["exp"], reverse=True):
        tail = f"{one_in(o['hi'])} high" if o["hi"] < 0.5 else f"{one_in(o['lo'])} low" if o["lo"] < 0.5 else ""
        print(f"{o['team']:26s} {o['n']:5d} {o['per_match']:6.1f} {o['xg']:5.1f} {o['xg_per']:7.3f} {o['exp']:5.1f} {o['goals']:5d}   {tail}")

    # is the spread in team conversion bigger than luck? (same moment test as finishing_skill.py, on teams)
    def spread(goals_by_team):
        R = np.array([goals_by_team[i] - sum(min(0.99, x * f) for x in xs) for i, (xs, f) in enumerate(cells)])
        V = np.array([sum(min(0.99, x * f) * (1 - min(0.99, x * f)) for x in xs) for xs, f in cells])
        return (R ** 2 - V).sum() / (V ** 2).sum()
    cells = [([s[0] for s in by_team[t]], G / X) for t in teams]
    obs = spread([sum(s[1] for s in by_team[t]) for t in teams])
    null = [spread([sum(rng.random() < min(0.99, x * f) for x in xs) for xs, f in cells]) for _ in range(2000)]
    print(f"\nteam conversion spread beyond luck: tau^2 {obs:.3f} vs null mean {np.mean(null):.3f}, "
          f"p = {np.mean(np.array(null) >= obs):.3f}")

    # inside the focus team: who delivered
    f = next(fv for fv, t in factors if t == focus)
    tsp = [r for r in sp if r["team"] == focus]
    print(f"\n{focus} set pieces by deliverer (benchmark x{f:.2f}, the rest of the league):")
    groups = defaultdict(list)
    for r in tsp:
        groups[r["assister"] or "(unassisted)"].append(r)
    for who, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        ps = [min(0.99, float(r["xg"]) * f) for r in rs]
        g = sum(int(r["goal"]) for r in rs)
        hi, lo = odds(ps, g)
        tail = f"{one_in(hi)} high" if hi < 0.5 else f"{one_in(lo)} low" if lo < 0.5 else ""
        print(f"  {who:24s} shots {len(rs):3d}  xG {sum(float(r['xg']) for r in rs):5.2f}  exp {sum(ps):5.2f}  goals {g:2d}  {tail}")
    others = [r for r in tsp if r["assister"] and r["assister"] != "Bruno Fernandes"]
    ps = [min(0.99, float(r["xg"]) * f) for r in others]
    g = sum(int(r["goal"]) for r in others)
    hi, lo = odds(ps, g)
    print(f"  all other deliverers combined: shots {len(others)}, exp {sum(ps):.2f}, goals {g}  "
          f"{one_in(hi) + ' high' if hi < 0.5 else one_in(lo) + ' low' if lo < 0.5 else ''}")
    heads = defaultdict(lambda: [0, 0.0, 0])
    for r in tsp:
        h = heads[r["shooter"]]
        h[0] += 1; h[1] += float(r["xg"]); h[2] += int(r["goal"])
    print(f"  top {focus} set-piece shooters: " + ", ".join(f"{k} {v[2]} from {v[1]:.1f}" for k, v in sorted(heads.items(), key=lambda kv: -kv[1][1])[:5]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "Manchester United")
