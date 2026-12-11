"""xG-assisted and the exact assist distribution for one player, per season.

Uses the Understat shot archive (worldfootballR_data release understat_shots).
Each shot a player assisted is one Bernoulli trial with p = shot xG, so the
number of assists follows a Poisson-binomial distribution.

    python3 xg_assisted.py epl_shot_data.rds "Bruno Fernandes"
"""
import sys
from collections import defaultdict

from rds import read_data_frame


def poisson_binomial(ps):
    pmf = [1.0]
    for p in ps:
        nxt = [0.0] * (len(pmf) + 1)
        for k, q in enumerate(pmf):
            nxt[k] += q * (1 - p)
            nxt[k + 1] += q * p
        pmf = nxt
    return pmf


def assisted_shots(cols, player):
    by_season = defaultdict(list)
    for i, a in enumerate(cols["player_assisted"]):
        if a == player and cols["result"][i] != "OwnGoal":
            by_season[int(cols["season"][i])].append((cols["xG"][i], cols["result"][i] == "Goal"))
    return by_season


def main(path, player):
    cols = read_data_frame(path)
    print(f"{player}: shots assisted, xG-assisted, assists, exact P(<= actual), P(>= actual)")
    for season, shots in sorted(assisted_shots(cols, player).items()):
        ps = [xg for xg, _ in shots]
        actual = sum(goal for _, goal in shots)
        pmf = poisson_binomial(ps)
        print(f"  {season}-{(season + 1) % 100:02d}  shots {len(ps):3d}  xGA {sum(ps):5.2f}  assists {actual:2d}  "
              f"P(<=) {sum(pmf[:actual + 1]):6.1%}  P(>=) {sum(pmf[actual:]):6.1%}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
