"""Build the assist-odds page: shot CSVs from league_xga.py -> one self-contained HTML file.

Only assisted shots go in. The page computes every distribution in the browser,
so any filter (season window, situation, team, xG basis) is exact.

    python3 build_assist_page.py            # writes data/processed/assist_odds.html
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
TEMPLATE = Path(__file__).resolve().parent / "assist_page.html"


def main():
    seasons, fixtures, players, teams, hows, shots = [], [], [], [], [], []
    index = {}

    def idx(table, key, value):
        k = (id(table), key)
        if k not in index:
            index[k] = len(table)
            table.append(value)
        return index[k]

    for path in sorted(PROCESSED.glob("shots_*.csv")):
        for r in csv.DictReader(open(path)):
            if not r["assister"]:
                continue
            s = idx(seasons, r["season"], r["season"])
            f = idx(fixtures, r["fixture"], [r["date"], r["home"], r["away"]])
            shots.append([s, f, idx(teams, r["team"], r["team"]), idx(players, r["assister"], r["assister"]),
                          idx(players, r["shooter"], r["shooter"]), round(float(r["xg"]) * 10000), int(r["goal"]),
                          int(r["set_piece"]), idx(hows, r["how"], r["how"])])
    data = dict(seasons=seasons, fixtures=fixtures, players=players, teams=teams, hows=hows, shots=shots)
    html = TEMPLATE.read_text().replace("__DATA__", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    out = PROCESSED / "assist_odds.html"
    out.write_text(html)
    print(f"{len(shots)} assisted shots, {len(players)} players -> {out} ({len(html) / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
