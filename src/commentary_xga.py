"""xG-assisted for one team-season by joining Opta commentary to FotMob shot maps.

The Premier League's Pulselive API serves Opta's text commentary, which names
the assister on every attempt ("... Assisted by X with a cross."). FotMob's shot
map has xG per shot but no assister. Matching the two by match, shooter and
minute gives every shot with both its assister and its xG.

    python3 commentary_xga.py 2025-26 "Manchester United" "Bruno Fernandes"

Raw pages are cached under data/raw/, so reruns make no requests.
"""
import gzip
import json
import random
import re
import sys
import time
import unicodedata
from datetime import datetime
import urllib.request
from pathlib import Path

from xg_assisted import poisson_binomial

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PULSE = "https://footballapi.pulselive.com/football"
PL_COMPSEASON = {"2025-26": 777, "2024-25": 719, "2023-24": 578, "2022-23": 489, "2021-22": 418}
PL_TEAM = {"Manchester United": 12}
FOTMOB_TEAM = {"Manchester United": 10260}


def fetch(url, cache, headers=(), delay=1.5):
    cache = RAW / cache
    if cache.exists():
        return cache.read_text()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip", **dict(headers)})
    for attempt in range(4):
        try:
            r = urllib.request.urlopen(req, timeout=30)
            body = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            if not body.strip():
                raise ValueError(f"empty response from {url}")
            break
        except Exception:
            if attempt == 3:
                raise
            time.sleep(5 * 2 ** attempt)
    time.sleep(delay + random.uniform(0, 0.5))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(body)
    return body.decode()


def next_data(html):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    return json.loads(m.group(1))["props"]["pageProps"]


def norm(name):
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace("-", " ").split()


def same_player(a, b):
    a, b = norm(a), norm(b)
    return a == b or a[-1:] == b[-1:] or bool(set(a) & set(b) - {"de", "da", "van", "der", "dos"})


# --- Opta commentary (Pulselive) -------------------------------------------------

SHOOTER = re.compile(r"^(?:Attempt \w+\. |Goal! [^.]*\. |Penalty \w+[.!] (?:Still [^.]*\. )?)?(.+?) \(([^)]+)\)")
ASSIST = re.compile(r"Assisted by (.+?)(?: with | following |\.$|\. )")
OUTCOME = {"goal": "Goal", "miss": "Miss", "post": "Post", "attempt saved": "Saved", "attempt blocked": "Blocked",
           "penalty saved": "Saved", "penalty missed": "Miss", "penalty goal": "Goal", "penalty miss": "Miss"}


def commentary_attempts(fixture_id):
    data = json.loads(fetch(f"{PULSE}/fixtures/{fixture_id}/textstream/EN?pageSize=1000&sort=asc",
                            f"pulselive/textstream_{fixture_id}.json", {"Origin": "https://www.premierleague.com"}, 1.0))
    out = []
    for e in data["events"]["content"]:
        kind, text = e.get("type"), e.get("text") or ""
        if kind not in OUTCOME or text.startswith("Own Goal"):
            continue
        m = SHOOTER.match(text)
        if not m:
            continue
        label = (e.get("time") or {}).get("label") or "0"
        base, _, added = label.partition("+")
        a = ASSIST.search(text)
        out.append(dict(minute=int(base) + int(added or 0), shooter=m.group(1), team=m.group(2),
                        assister=a.group(1) if a else None, how=text[a.end(1):].strip(" .") if a else None,
                        outcome=OUTCOME[kind], text=text))
    return out


def pl_fixtures(season, team):
    data = json.loads(fetch(f"{PULSE}/fixtures?comps=1&compSeasons={PL_COMPSEASON[season]}&teams={PL_TEAM[team]}"
                            "&page=0&pageSize=60&statuses=C&sort=asc",
                            f"pulselive/fixtures_{season}_{PL_TEAM[team]}.json", {"Origin": "https://www.premierleague.com"}, 1.0))
    return [dict(id=int(f["id"]), home=f["teams"][0]["team"]["name"], away=f["teams"][1]["team"]["name"],
                 date=f["kickoff"]["label"], millis=f["kickoff"]["millis"]) for f in data["content"]]


# --- FotMob shot maps ---------------------------------------------------------------

def fotmob_fixtures(season, team):
    y = season[:4]
    pp = next_data(fetch(f"https://www.fotmob.com/leagues/47/matches/premier-league?season={y}-{int(y) + 1}",
                         f"fotmob/pl_fixtures_{season}.html"))
    tid = FOTMOB_TEAM[team]
    return [m for m in pp["fixtures"]["allMatches"]
            if m["status"].get("finished") and tid in (int(m["home"]["id"]), int(m["away"]["id"]))]


def fotmob_shots(match_id):
    pp = next_data(fetch(f"https://www.fotmob.com/match/{match_id}", f"fotmob/match_{match_id}.html"))
    names = {t["id"]: t["name"] for t in pp["header"]["teams"]}
    out = []
    for s in pp["content"]["shotmap"]["shots"]:
        if s.get("isOwnGoal"):
            continue
        outcome = "Blocked" if s["isBlocked"] else {"Goal": "Goal", "Miss": "Miss", "Post": "Post", "AttemptSaved": "Saved"}.get(s["eventType"], s["eventType"])
        out.append(dict(minute=s["min"] + (s.get("minAdded") or 0), alt_minute=s["min"], shooter=s["playerName"],
                        team=names.get(s["teamId"], ""), xg=s["expectedGoals"] or 0.0, outcome=outcome,
                        xgot=s.get("expectedGoalsOnTarget"), situation=s.get("situation"), shot_type=s.get("shotType")))
    return pp["header"]["teams"], out


def utc_millis(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000


# --- join -----------------------------------------------------------------------------

def join(comm, shots):
    """One-to-one match of commentary attempts to FotMob shots, best candidates first."""
    cands = []
    for i, c in enumerate(comm):
        for j, s in enumerate(shots):
            if not same_player(c["shooter"], s["shooter"]):
                continue
            dt = min(abs(c["minute"] - s["minute"]), abs(c["minute"] - s["alt_minute"]))
            if dt <= 2:
                cands.append((dt + (c["outcome"] != s["outcome"]) * 1.5, i, j))
    used_c, used_s, pairs = set(), set(), []
    for _, i, j in sorted(cands):
        if i not in used_c and j not in used_s:
            used_c.add(i), used_s.add(j)
            pairs.append((comm[i], shots[j]))
    return pairs, [c for i, c in enumerate(comm) if i not in used_c], [s for j, s in enumerate(shots) if j not in used_s]


def main(season, team, player):
    fm = fotmob_fixtures(season, team)
    pl = pl_fixtures(season, team)
    print(f"{team} {season}: {len(pl)} Pulselive fixtures, {len(fm)} FotMob fixtures")
    assisted, unmatched_c, unmatched_s, n_pairs = [], 0, 0, 0
    for f in pl:
        fm_match = next((m for m in fm if abs(utc_millis(m["status"]["utcTime"]) - f["millis"]) < 36 * 3600e3), None)
        if fm_match is None:
            print("  no FotMob match for", f)
            continue
        comm = commentary_attempts(f["id"])
        _, shots = fotmob_shots(fm_match["id"])
        pairs, uc, us = join(comm, shots)
        n_pairs, unmatched_c, unmatched_s = n_pairs + len(pairs), unmatched_c + len(uc), unmatched_s + len(us)
        for c, s in pairs:
            if c["assister"] and same_player(c["assister"], player) and norm(c["assister"])[-1] == norm(player)[-1]:
                assisted.append((s["xg"], c["outcome"] == "Goal", f["date"], c["shooter"]))
        for c in uc:
            if c["assister"] and norm(c["assister"])[-1] == norm(player)[-1]:
                print(f"  UNMATCHED {player} chance: {f['home']} v {f['away']} {c['minute']}' {c['text'][:110]}")
    print(f"joined {n_pairs} shots; unmatched: {unmatched_c} commentary, {unmatched_s} FotMob")
    ps = [x for x, *_ in assisted]
    actual = sum(g for _, g, *_ in assisted)
    pmf = poisson_binomial(ps)
    print(f"{player}: {len(ps)} shots assisted, xG-assisted {sum(ps):.2f}, assists {actual}, "
          f"P(<= actual) {sum(pmf[:actual + 1]):.2%}, P(>= actual) {sum(pmf[actual:]):.3%}")
    return assisted, pmf


if __name__ == "__main__":
    main(*sys.argv[1:4])
