"""Every assisted shot in a Premier League season: Opta commentary joined to FotMob xG.

League-wide version of commentary_xga.py. Pairs all Pulselive fixtures with
FotMob matches, joins each commentary attempt to its FotMob shot (same team,
same shooter, minute within 2), and writes one row per joined shot to
data/processed/shots_<season>.csv. Assister names are Opta's, so players are
keyed by their commentary name.

    python3 league_xga.py 2025-26            # fetches what isn't cached
    python3 league_xga.py 2025-26 --cached   # only matches already cached

Requests are sequential (one worker): ~1s apart for Pulselive, ~1.5s for FotMob.
"""
import csv
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path

from commentary_xga import (PL_COMPSEASON, PULSE, RAW, commentary_attempts, fetch, join, next_data,
                            same_player, utc_millis)
import commentary_xga

OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
# Set pieces by FotMob's situation. Opta's commentary tag ("following a corner") is NOT usable as a
# filter: in 2025-26 it was on 88% of set-piece goals but only 44% of set-piece misses.
SET_PIECE = {"FromCorner", "SetPiece", "FreeKick", "ThrowInSetPiece"}
SET_PIECE_TAGS = ("corner", "set piece", "free kick")


def pl_fixtures_all(season):
    data = json.loads(fetch(f"{PULSE}/fixtures?comps=1&compSeasons={PL_COMPSEASON[season]}"
                            "&page=0&pageSize=400&statuses=C&sort=asc",
                            f"pulselive/fixtures_{season}_all.json", {"Origin": "https://www.premierleague.com"}, 1.0))
    assert data["pageInfo"]["numPages"] == 1, data["pageInfo"]
    return [dict(id=int(f["id"]), home=f["teams"][0]["team"]["name"], away=f["teams"][1]["team"]["name"],
                 date=f["kickoff"]["label"], millis=f["kickoff"]["millis"]) for f in data["content"]]


def fotmob_fixtures_all(season):
    y = season[:4]
    pp = next_data(fetch(f"https://www.fotmob.com/leagues/47/matches/premier-league?season={y}-{int(y) + 1}",
                         f"fotmob/pl_fixtures_{season}.html"))
    return [m for m in pp["fixtures"]["allMatches"] if m["status"].get("finished")]


def similarity(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def pair_fixtures(pl, fm):
    """Pulselive fixture -> FotMob match: kickoff within 36h, then the closest home/away names."""
    pairs = {}
    for f in pl:
        cands = [m for m in fm if abs(utc_millis(m["status"]["utcTime"]) - f["millis"]) < 36 * 3600e3]
        if cands:
            best = max(cands, key=lambda m: similarity(f["home"], m["home"]["name"]) + similarity(f["away"], m["away"]["name"]))
            pairs[f["id"]] = best
    # every Pulselive team must map to exactly one FotMob team
    mapping = {}
    for f in pl:
        m = pairs.get(f["id"])
        if m:
            for side in ("home", "away"):
                mapping.setdefault(f[side], set()).add(m[side]["name"])
    bad = {k: v for k, v in mapping.items() if len(v) > 1}
    assert not bad, f"inconsistent team pairing: {bad}"
    return pairs


def is_cached(cache):
    return (RAW / cache).exists()


def main(season, cached_only=False):
    pl, fm = pl_fixtures_all(season), fotmob_fixtures_all(season)
    pairs = pair_fixtures(pl, fm)
    print(f"{season}: {len(pl)} Pulselive fixtures, {len(fm)} FotMob, {len(pairs)} paired", flush=True)
    rows, stats = [], dict(skipped=0, matches=0, joined=0, un_comm=0, un_fm=0, un_assisted=0)
    for k, f in enumerate(pl):
        m = pairs.get(f["id"])
        if m is None:
            print("  no FotMob match for", f)
            continue
        if cached_only and not (is_cached(f"pulselive/textstream_{f['id']}.json") and is_cached(f"fotmob/match_{m['id']}.html")):
            continue
        try:
            comm = commentary_attempts(f["id"])
            teams, shots = commentary_xga.fotmob_shots(m["id"])
        except Exception as e:
            print(f"  SKIPPED {f['home']} v {f['away']} ({f['id']}): {e!r}", flush=True)
            stats["skipped"] += 1
            continue
        # side (0 home, 1 away) on both feeds, so the join can't cross teams
        for c in comm:
            c["side"] = 0 if similarity(c["team"], f["home"]) >= similarity(c["team"], f["away"]) else 1
        for s in shots:
            s["side"] = 0 if s["team"] == teams[0]["name"] else 1
        pairs_ = []
        for side in (0, 1):
            p, uc, us = join([c for c in comm if c["side"] == side], [s for s in shots if s["side"] == side])
            pairs_ += p
            stats["un_comm"] += len(uc)
            stats["un_fm"] += len(us)
            stats["un_assisted"] += sum(1 for c in uc if c["assister"])
        stats["matches"] += 1
        stats["joined"] += len(pairs_)
        for c, s in pairs_:
            how = (c["how"] or "").lower()
            rows.append(dict(season=season, fixture=f["id"], fotmob_match=m["id"], date=f["date"],
                             home=f["home"], away=f["away"], team=f["home"] if c["side"] == 0 else f["away"],
                             minute=c["minute"], shooter=c["shooter"], assister=c["assister"] or "",
                             how=c["how"] or "", set_piece=int(s["situation"] in SET_PIECE),
                             sp_tag=int(any(t in how for t in SET_PIECE_TAGS)),
                             fm_situation=s["situation"], shot_type=s["shot_type"],
                             xg=round(s["xg"], 5), xgot=round(s["xgot"], 5) if s["xgot"] is not None else "",
                             outcome=c["outcome"], goal=int(c["outcome"] == "Goal")))
        if (k + 1) % 20 == 0:
            print(f"  {k + 1}/{len(pl)} fixtures, {stats}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"shots_{season}.csv"
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"done: {stats}; wrote {len(rows)} shots to {path}")


if __name__ == "__main__":
    main(sys.argv[1], "--cached" in sys.argv)
