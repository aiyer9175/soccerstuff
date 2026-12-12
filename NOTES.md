# Soccer research notes

Carried over from a Claude Code session on the Mac (2026-12-11).

## Research project

Soccer research project started 2026-12-11. The user plans to do bulk runs (scraping, model fits) on the server, not the laptop. Main sources: FotMob (xG, shot maps, season stat lists), the Premier League's Pulselive API (Opta commentary that links passes to shots), and the Understat archive (2014-15 to 2024-25). See the source sections below. Understat's live site is down. FBref reportedly lost Opta advanced stats in early 2026 (and returns 403 from the server).

**Why:** the user wants to explore questions they find underexplored, and designs that avoid the usual confounds (quality, regression to the mean, selection).
**How to apply:** the user often wants to discuss ideas only. They stopped two runs mid-flight with "don't scrape now". Don't start scraping or bulk jobs unless explicitly asked. Treat ideas below as the agreed starting point.

Ranked/agreed ideas and designs:
- **Scoring first:** in-game model (Poisson/Dixon-Coles, pre-match closing odds from football-data.co.uk as strength, time, score). Does a first goal beat its model value, especially underdogs? Condition on xG diff at goal time for "not playing well". Example: Milan 3-0 Sunderland (UEL, 2026-12-10), opener was a 0.01 xG goal.
- **Luck vs planned is TEAM-level** (the user corrected this). Step 1: luck share of standings (observed points variance minus a simulated equal-teams league). Step 2: break points minus xPts into finishing (G−xG), shot placement (xGOT−xG), opponent finishing/keeper, xG→points timing, luck inside xG (deflections, errors), discrete events (pens, reds, VAR), availability. Test which pieces repeat (split-half, year-to-year). Step 3: teams whose system xG misprices (cutbacks, counters, Brentford set pieces) = planned, not luck. Example: Man Utd 0-4 Brentford 2026-11-28, xG 2.43 each; Utd xGOT 0.78, Brentford 4 goals from 1.94 xGOT.
- **Game phases and post-lead drop-offs:** compare within match (removes player quality). Main trap is regression to the mean (teams score during dominant spells). Control with near-misses (big saves, woodwork, cleared off line), VAR-disallowed goals, and goals that don't reflect dominance (OGs, pens, screamers). Intent vs forced: shot volume vs quality conceded, fast-break shots for the leader, incentives (time, margin, draw-enough games, second legs), defensive subs. Phases: event studies and an HMM on momentum/xG.
- **Elite attackers and "basketball games":** the user's hypothesis is that teams with elite finishers accept open games. If a team has a per-chance edge, more events actually lower outcome variance for them. Test openness × prior finishing edge vs results relative to odds. The edge must come from prior seasons.
- **Game management:** the user thinks only prime City (17-18, 22-23) could kill games with possession, and that "offense is the best defense" is fading unless the quality gap is big. Test: opponent shot VOLUME per minute while leading late (suffocation = no volume; a low block = volume but low xG). Natural experiments: 5 subs (PL permanent 2022-23), the stoppage-time crackdown (2023-24), the set-piece boom. 17-18 is outside FotMob shot coverage.
- **Tactical eras (PL):** league-average style shifts with change-point detection (PELT/Bayesian), dispersion between teams (homogenization), and changing payoffs to style. Also archetype mix (clustering/NMF) and diffusion/coaching trees. Data tiers: football-data.co.uk 2000+, Understat archives, FotMob 2021+, StatsBomb open PL 2015-16 and 2003-04, Wyscout 2017-18. Limit: shot data sees how attacks end, not build-up or pressing.
- **WPA/EPA analogs:** use expected league points added (3·P(W)+P(D)) per goal/shot (xG × ΔxPts), keeper saves (xGOT × ΔxPts), and a leverage index. Doable with FotMob alone. The EPA/play analog = possession value (xT/VAEP/OBV/EPV), which needs event data.
- **Team share of value by player:** volume share vs value share; concentration (HHI/Gini), replaceability (on/off), portability across transfers, creation vs finishing (unselfishness). Pitfalls: negative values, positional baselines, compositional data. FotMob-only version: share of team xG+xA.
- **Player pairs / complementary archetypes:** stints from FotMob lineups + subs + shot times, with/without and RAPM with pair terms (thin for individual pairs). Archetype pairs pool the data and test supermodularity. Confounds: coaches drop bad pairings (selection), roles change with partners, AND thin squads force pairings (the user's point). Use the size of the choice set (available CBs) to separate forced vs chosen pairings, and injuries to OTHER CBs as an instrument. Watch for injury crises clustering and tactical switches (back 3).
- **Assist luck (e.g., Bruno Fernandes):** the active study; see the "Assist luck study" section.
- Other ideas from the first list (lower priority / need event or tracking data): league→PL translation (MLE-style, selection bias), how real on-ball metrics are (reliability, transfers), dribble volume × success (selection = coach trust), two-footedness (StatsBomb body part), "good hips"/turning (needs 360/tracking), unselfishness (needs 360), defender quality (hardest), deep midfielders/central line-breaking (possession value + under_pressure). The user's NFL analogy about passing over the middle was cut off and never finished.

## Assist luck study

### Framework (agreed 2026-12-11)

One framework, not separate projects: a player's actual assists vs the distribution of assists he could have had, given his chances. Each version only changes the per-chance probability p_i fed into the Poisson-binomial:

| Version | p_i | Question |
|---|---|---|
| xA | pass-level xA (only season/match totals available → binomial bound) | Did his passes turn into assists at the expected rate? |
| xG-assisted | xG of each shot he assisted | Did the shots he set up go in? |
| Shooter-adjusted | xG adjusted by the shooter's shrunk finishing (from OTHER seasons) | Given who he passed to, was he unlucky? |
| Swapped shooters | xG with league-average or another team's finishers | What would he have had with different teammates? |

The user's intended output: the % chance of each possible assist total (the full distribution), with the actual total marked, per season. Decomposition: assists = chance volume × chance quality (xG per chance) × conversion (goals/xG). Team context (possession, settled play, time on the ball) mostly drives volume and quality, which xG already captures; luck lives in conversion. Context that xG can't see (set-piece design/delivery, defender pressure, game state, shooter quality, keeper) goes into the model as covariates.

### Findings so far

- **xA calibration (FotMob, league totals):** xA/assists = 0.92 (22-23), 0.89 (24-25), 0.99 (25-26). It drifts, so calibrate per season, never with a flat factor. In 24-25 the gap grows with xA: players with up to ~3 xA got about their xA in assists, players with 4+ got ~1.2× (likely teammate quality). Players with exactly 6 assists averaged 4.8 xA (range 3.1–7.4); starting from xA bands is close to 1:1, but starting from assist totals shows overperformers (selection on outcome).
- **Understat calibration (assisted goals / xG-assisted):** 19-20 0.90, 20-21 0.94, 21-22 0.95, 22-23 0.88, 23-24 0.91, 24-25 0.88. Understat xG runs high on assisted shots.
- **Bruno by season, xG-assisted (Understat, calibrated):** 19-20 (from Jan) 7 vs 2.5 (P>= 0.6%); 20-21 12 vs 10.8; 21-22 6 vs 8.4; **22-23 8 vs 15.2 (P<= 1.6%; raw 17.3 xGA, P<= 0.3%)**; 23-24 8 vs 12.0 (P<= 12%); 24-25 10 vs 9.0.
- **Bruno 22-23:** FotMob pass-based xA said 10.7 (P<=8 ≈ 17–25%, mild), but his passes produced 17.3 xG of shots. The shortfall was teammates' finishing, spread across shooters (Rashford 6 from 7.2, Antony 0 from 1.9, Martial 0 from 1.8, Casemiro, Eriksen, Dalot; biggest miss Dalot 0.62 v Leicester). The user thinks this is one of the most understated creative seasons ever. Among seasons seen so far by xG-assisted: KDB 19-20 20.6, Özil 15-16 17.6, **Bruno 22-23 17.3**, KDB 22-23 16.3, KDB 16-17 15.9, Salah 24-25 15.4. A full ranking of all seasons by xG-assisted hasn't been run.
- **Bruno 25-26 (Opta commentary + FotMob xG):** 21 assists (PL single-season record), 138 shots assisted (Opta: 136 chances created), xG-assisted 14.22, exact P(>=21) = 3.3% (~1 in 30). Not yet calibrated (FotMob assisted-shot calibration needs all 380 matches). Season-total xA version: 12.3 xA, P(>=21) ≈ 1.1%. By shooter: Casemiro 6 from 2.37 (+3.6), Sesko 4 from 2.49, Mount 2 from 0.53, Dorgu 2 from 0.75; Mbeumo 2 from 2.95 (−0.95). The user says 32 big chances created, second most in a PL season (not yet verified; FotMob season lists have it).
- **Bruno 25-26 by chance type. CORRECTED 2026-12-11:** the first split used Opta's commentary tag ("following a corner"), which is selected on outcome: league-wide it's on 88% of set-piece goals but only 44% of set-piece misses (by FotMob situation). That made tagged set pieces convert at 1.35× xG and produced the bogus "11 from 3.09, ~1 in 37,000". **With FotMob's situation (FromCorner, SetPiece, FreeKick, ThrowInSetPiece): set pieces 11 from 5.12 xG on 49 chances, 1 in 133 raw, ~1 in 290–540 against other teams' conversion; open play 10 from 9.02 (normal).** Still the core of his surplus and still unusual, but not extreme. Never use the commentary tag as a filter; `league_xga.py` keeps it only as `sp_tag`.
- **22-23 vs 25-26 are mirror images** on xG-assisted (the user's call): similar chance creation, opposite conversion (−7 vs +7).
- **Record seasons (Understat 2014-15..2024-25):** KDB 19-20 20 assists vs 20.6 xGA (P(>=20) 39% calibrated): no luck, all chance quality (Agüero 6 from 3.5, Sterling 5 from 5.0, Jesus 3 from 4.3). A stacked team raises the EXPECTED total; Bruno's record needed about +7 of conversion on top. Biggest luck among top seasons: Fàbregas 14-15 18 vs 10.1, Sané 17-18 15 vs 9.0. The models differ (Understat vs Opta xG); for like-for-like, run the commentary method on City 19-20 (if FotMob has 19-20 shot maps).
- **Wording:** keep "creation" (volume and chance quality: Bruno elite, most chances in 24-25 and 25-26) separate from "conversion" (goals beyond xG: probably near average over his career once shrunk). Don't call either one "skill" on its own.

### League-wide 2025-26 (done 2026-12-11)

- **Data:** `src/league_xga.py 2025-26` → data/processed/shots_2025-26.csv: 380 matches, 9,483 shots joined (incl. 92 penalties), 20 unmatched each side, 11 assisted attempts unmatched. Team side enforced in the join. Penalty commentary types are "penalty goal/saved/miss" (fixed; earlier runs dropped them).
- **Page:** "Assist Odds" artifact https://claude.ai/artifact/6XdMKUnYJfs3rB7GEu8DAS (private). `src/build_assist_page.py` embeds assisted shots into `src/assist_page.html`; distributions computed in the browser. Filters: season range, situation, raw/calibrated (leave-own-team-out, per season × situation), team, min chances (25 per season); boards Luckiest / Unluckiest / Most above xG / Conversion / Creation; player view, compare mode.
- **Calibration on assisted shots (FotMob situation):** open play 0.93, set pieces 0.86. All set-piece shots (assisted or not): 266 goals from 288.1 xG (0.92). Assister credit is NOT outcome-dependent (61% of set-piece shots and 79% of open-play shots have an assister, goal or not).
- **Finishing skill (`src/finishing_skill.py`):** one season can't detect shooter skill. Excess spread over the luck null: all non-pen p = 0.40, footed p = 0.17, headers p = 0.28. Split-half reliability of goals − xG ≈ 0 (headers +0.43 on only 16 shooters); xGOT − xG slightly steadier (footed +0.14). Point estimates: skill SD 0.08 logit overall, 0.25 on headers, both with 90% ranges from 0. So one-season shrinkage is ~90–99%: Semenyo +6.9 → +0.3, Cunha +3.5 → +0.1, Haaland +2.3 → +0.2. **Casemiro headers 8 from 2.3 xG (+5.7), the league's biggest outlier → +0.6 shrunk (up to ~+3 at the top of the τ range).** Implication: shooter adjustment needs multi-season data; in-season, a creator's surplus from teammates' finishing is mostly luck too. The Conversion board is mostly noise within a season.
- **Team set pieces (`src/team_set_pieces.py`, FotMob situation, each team vs the other 19):** leave-one-team-out league factor 0.90 (without Liverpool) to 0.95 (without Brentford), so no single team drives it. Team conversion spread beyond luck: p = 0.22 (not detectable in one season). Extremes: Liverpool 18 from 10.9 expected (1 in 57 high), Utd 19 from 13.5 (1 in 14), Brentford 10 from 17.7 (1 in 52 low), Palace 10 from 16.0. Arsenal: most set-piece xG (21.4, 0.124 xG/shot) but conversion near normal (23 from 19.5): their edge is volume and quality, not conversion.
- **Utd by deliverer:** Bruno 11 from 4.63 expected (1 in 293); all other deliverers combined 3 from 5.36 (1 in 5 low); unassisted 5 from 3.48. So Utd's set-piece surplus is all Bruno's deliveries, not a Utd-wide routine effect. Casemiro: 8 set-piece goals from 4.1 xG (all deliverers). Next: Casemiro's and Bruno's set pieces in 21-22..24-25 (backfill).

### Casemiro set-piece hypothesis (the user's)

Casemiro was genuinely elite on set pieces, so much of Bruno's 25-26 +7 may belong to the target rather than the deliverer. It's plausible as a real skill: timing, attacking the ball, strength. Those are stable physical traits, and xG doesn't know who's heading, so it would misprice him systematically. Estimate his set-piece effect separately from open-play finishing. Tests:
- Casemiro's set-piece headers in 22-23..24-25 (Understat archive, no requests).
- Casemiro from other players' deliveries.
- Bruno's deliveries to other targets (Maguire, de Ligt, ...).

Caution: 6 goals from 1.5 xG is a small sample, so shrink it.

### Checks before trusting the set-piece result

1. Hand-check Bruno's 25 set-piece shots (commentary line next to the FotMob shot and its xG).
2. Direct delivery vs second-phase pass ("following a set piece situation" may be after a clearance).
3. Opta assist credit on flick-ons.
4. No penalties or own goals in the assisted set.
5. What Opta's xG already conditions on (set piece, cross, header, big-chance flag?).
6. League-wide calibration by chance type (headers, crosses, through balls, set pieces).
7. Possession as the unit: P(possession scores) = 1 − Π(1 − xG); matters most for set-piece scrambles.
8. The set-piece split was post hoc: validate out of sample (other seasons, other creators).
9. Leave-one-out without Casemiro.
10. Record-holder selection: compare against all creators.
11. Same routine, different taker (Utd set pieces from others).
12. Same target, different deliverer (Casemiro from others, other seasons).
13. Timing: did it start with a coaching or personnel change mid-season?
14. Opponents and keepers on those chances.
15. KDB vs Bruno like-for-like on Opta xG.
16. Don't mix Understat and Opta xG across seasons; rebuild on Opta, or keep the two separate.

Cheap on cached data: 1, 2, 4, 9, 11, partly 7. The top three: 1–2, 8, 11.

### Ranking process (four leaderboards, never mixed)

| Leaderboard | Metric | Answers | Qualifier |
|---|---|---|---|
| Luck | tail probability (mid-p) or z = (A − E)/SD | How unlikely was this, given the chances? | light: 30+ shots set up |
| Size | A − E (assists) | Who got the most extra assists? | ~900 mins to trim noise |
| Conversion | posterior creator effect (Bayesian shrinkage, pooled seasons) | Whose chances reliably beat xG? | shrinkage is the threshold; ~20 shots for readability |
| Creation | xG-assisted / xA per 90, possession-adjusted (share of team xG, per 100 team touches) | Who creates the most and best chances? | yes: ~1,350 mins (~40% of team minutes) |

Process: population = all creators in the league-season above the qualifier; check sensitivity at 900/1,350/1,800 mins; show who just missed. Calibrate per season, use possessions as units, rank open play and set pieces separately, and show shooter-adjusted next to raw. Rank uncertainty: simulate and report ranges/tiers. Show the expected number of extreme seasons by chance next to the luck board. Funnel plot per season plus a table (surprise, size, conversion posterior, creation). Big chances created (Opta's analyst judgment) goes alongside xG-assisted, not instead of it.

### Leaderboard page spec

- **Season window:** single season, range, or career. Store per player-season-situation: n shots, Σ xG, Σ xG(1−xG), assists; all additive, so any window is a sum. Keep shot lists for exact distributions in the browser. Calibrate each season BEFORE pooling.
- **Adaptive qualifiers:** (1) scaled to the window: minutes = share of team minutes available (e.g. 40%), shots = per-match rate × matches, so in-progress seasons work like a batting title (3.1 PA per team game); (2) reliability-based: each board's minimum = the sample where split-half reliability reaches ~0.5, or qualify by posterior width. Offer both, plus a manual slider.
- Shrinkage τ re-estimated per window; multiple-comparison note scales with the number of player-seasons; rank ranges narrow with longer windows.
- **Filters:** season range, situation (all/open play/set pieces), leaderboard, threshold mode, shooter-adjusted on/off, "just missed" list.
- **Single-season player view** (click from a leaderboard): assists vs xA vs xG-assisted (raw/calibrated/shooter-adjusted) with league rank/percentile; the possible-assists chart; by shooter; by chance type; match-by-match running expected vs actual; biggest misses and luckiest goals; compare mode (e.g. Bruno 22-23 vs 25-26, Bruno 22-23 vs KDB 19-20).
- Size: ~7k assisted shots per season, ~45k rows for six seasons, a few MB embedded. Needs per-shot data for every season in the window (league-wide pulls + Opta backfill). The creation boards and the xA-based luck board can run earlier on FotMob season totals.

### Shooter adjustment (not built)

Nothing is shooter-adjusted yet; the "by shooter" tables are descriptive. Plan: each shooter's goals vs xG on ALL their shots, from other seasons only (leave-season-out), shrunk heavily; headers/set pieces separate from open-play footed shots; then logit(p) = logit(xG) + shooter effect per shot and rerun the distribution. 2014-15..2024-25 can be done now on the Understat archive. For 25-26, using Understat history would mix xG models, so the Opta backfill is the clean route.

### Bayesian layer (planned)

So far everything is "how surprising is the data if p = xG". The Bayesian part: logit P(goal) = logit(xG) + a_creator + b_shooter (+ situation + game state + keeper), a ~ N(0, τ²). Empirical Bayes τ = variance of (A − E) across player-seasons minus the chance variance (from the Poisson-binomial). Gives a "+X skill, +Y luck" split, pools a player's seasons (22-23 −7 and 25-26 +7 roughly cancel → evidence for luck), shrinks shooters (Casemiro), handles the winner's curse (record holders shrink hardest), allows uncertain xG/calibration, and gives a posterior predictive for next season (Bruno 26-27 so far: 4 assists from 3.38 xA per FPL). Same "how much of the spread is real" question as team luck vs planned. A numpy grid approximation is enough; no scipy needed.

### Where each statistical method is used

Used so far:
- Poisson-binomial (exact DP): `src/xg_assisted.py` `poisson_binomial`, reused by `src/commentary_xga.py`; Bruno's Understat seasons, 25-26 join, set-piece split, KDB 19-20.
- Binomial bound (season xA spread evenly over chances created) and Poisson approximation: FotMob season totals (22-23, 24-25, 25-26).
- Tail probabilities P(<=), P(>=): every reported result.
- Calibration by ratio: FotMob xA/assists; Understat assisted goals/xGA.
- Conditioning comparison (xA bands vs "6 assists"): 24-25 selection-effect check.
- Descriptive breakdowns (by shooter, by chance type).
- Record linkage: `src/commentary_xga.py` `join()` (kickoff → shooter + minute, one-to-one, best match first).

Planned: possession-level probabilities (all distributions, esp. set pieces); mid-p and z-scores (luck board); funnel plots; empirical Bayes τ (conversion board, luck share); hierarchical logistic creator + shooter + situation + game state (shooter adjustment, Casemiro, skill/luck split); leave-season-out shooter priors; split-half/year-to-year reliability (persistence, adaptive qualifiers); rank simulation (all boards); multiple-comparison accounting (luck board, set-piece finding); out-of-sample validation (set pieces); posterior predictive checks (validation, forecasts); two-way fixed effects (AKM-style cross-check).

### Next steps (priority order)

**Backfill done 2026-12-11:** shots_2021-22..2025-26.csv, 380 matches each, joined 9,745 / 9,603 / 10,470 / 9,795 / 9,483; unmatched assisted attempts 3 / 18 / 14 / 46 / 11 (2024-25 is the weakest, still <1%). Page rebuilt with all five seasons (36,436 assisted shots, 1.2 MB). Empty Pulselive responses now retry instead of being cached; a failing match is skipped and logged.
- **Bruno by season (Opta/FotMob, raw xG):** 21-22 5 from 8.1; **22-23 7 from 16.3 (P<= 0.3%)**; 23-24 8 from 11.7; 24-25 10 from 8.5; 25-26 21 from 14.1. Set pieces: 0 from 2.2, 0 from 3.0, 2 from 4.7, 3 from 3.0, **11 from 5.1**. So 21-22..24-25 set pieces were 5 from 12.9: 25-26 is a one-off, not a stable delivery edge. Five seasons pooled (calibrated): 51 from 55.9, 1 in 4 low, i.e. normal.
- **Casemiro headers:** 22-23 2 from 1.0 (9), 23-24 0 from 2.6 (20), 24-25 1 from 0.8 (10), 25-26 8 from 2.3 (22). No heading surplus before 25-26, so the user's fitness point (or luck) fits better than a stable heading skill.
- Five-season boards (calibrated, 125+ chances): luckiest Watkins 27 from 17.7 (1 in 130), unluckiest Robertson 5 from 12.8 (1 in 190); with 59 qualifiers about 0.5 such extremes are expected by chance.

Done 2026-12-11: league-wide 2025-26, the page, finishing-skill test, team set pieces, Utd deliverers, penalty fix, set-piece definition fix. Backfill 2021-22..2024-25 started (`league_xga.py` per season, logs in data/processed/pull_<season>.log; compSeasons 418/489/578/719).

1. When the backfill lands: check join rates per season, rebuild the page with all five seasons, rerun finishing_skill and team_set_pieces per season and pooled.
2. Persistence: Casemiro headers and Bruno set-piece deliveries 21-22..24-25; team set-piece conversion year to year; creator split-half/year-to-year (is the Conversion board noise?).
3. Shooter adjustment (leave-season-out, shrunk; headers separate) and a team set-piece effect, then the joint creator + shooter model.
4. Bruno 22-23 on Opta data vs the Understat version; verify the 32 big chances claim.
5. Possession units, set-piece hand check / delivery type.

Optional: Portugal via StatsBomb (Euro 2020, WC 2022, Euro 2024); 2026-27 from the couch site (the commentary method covers it anyway). No longer needed for this study: the 5-league FotMob scraper (PL only is enough) and pyreadr (the pure-Python reader works).

## Data sources (reachability checked from the server 2026-12-11)

- **Pulselive (premierleague.com API): works**, needs header `Origin: https://www.premierleague.com`. compSeasons: `/football/competitions/1/compseasons` (2026-27 = 841, 2025-26 = 777, 2024-25 = 719, 2023-24 = 578, 2022-23 = 489). Fixtures: `/football/fixtures?comps=1&compSeasons=777&teams=12&statuses=C&pageSize=60` (Man Utd = 12). **Commentary: `/football/fixtures/{id}/textstream/EN?pageSize=1000`**: this is Opta's text feed, and every attempt (goal, miss, saved, blocked, post) names the assister ("Assisted by X with a cross / following a corner / ..."). No xG. Join to FotMob shot maps by kickoff time (±36h), then shooter + minute (±2). That gives xG-assisted for any season. `src/commentary_xga.py <season> <team> <player>` does this; raw pages are cached in data/raw/ (gitignored). GOTCHA: pair fixtures by kickoff time, not team names ("Manchester United" shares a word with "Manchester City"). Utd 25-26: 1,027 of 1,038 attempts joined.
- **Understat live: DOWN.** Every URL (pages and the getLeagueData/getMatchData AJAX endpoints) returns the same "We will come back soon" placeholder with HTTP 200.
- **Understat archive: available.** GitHub release JaseZiv/worldfootballR_data tag `understat_shots`: epl_shot_data.rds (29MB, updated 2025-09-18), plus La Liga, Bundesliga, Serie A, Ligue 1, RFPL. Shots dated 2014-08-16 to 2025-09-14: full seasons 2014-15 to 2024-25 plus the first ~4 gameweeks of 2025-26. Columns: league, id, minute, result, X, Y, xG, player, h_a, player_id, situation, season (start year), shotType, match_id, home_team, away_team, home_goals, away_goals, date, player_assisted, lastAction. An uncompressed R .rds file (XDR v2). Read it with `src/rds.py` (pure Python, no installs; handles Latin-1 names). `src/xg_assisted.py <rds> "<player>"` prints xG-assisted per season with exact odds. Run both without `python3 -I` (sibling imports). Local copy currently in the session scratchpad; re-download from the release URL if missing.
- **FPL API: works.** fantasy.premierleague.com/api/bootstrap-static/ → elements with assists, expected_assists, expected_goals, minutes, creativity (current season). History back to 2016-17 in GitHub repo vaastav/Fantasy-Premier-League (data/<season>/); expected_* fields only from 2022-23. FPL xA is Opta (same as FotMob): a scrape check, not an independent model. FPL assists use FPL rules (rebounds, won pens). Also olbauday/FPL-Core-Insights (data/2024-2025..2026-2027, playerstats.csv).
- **StatsBomb open data: works** (raw.githubusercontent.com). Full events with key_pass_id. Relevant: Euro 2020, WC 2022, Euro 2024 (Bruno with Portugal), PL 2015-16 and 2003-04.
- **couch-pl-match-database.bubblyglobe19.chatgpt.site:** someone's ChatGPT-hosted app serving **Opta-style event data for PL 2026-27, GW1–14 (140 matches, ~1,460 events each)**, plus UCL. Endpoints: GET /api/catalog (match list + 117 column names), GET /api/events/{matchId} (rows are arrays in column order, ~1MB per match), /api/leaders, /api/reports, POST /api/pass-map (CSV export), /api/passing-partners, /api/pitch-map, /api/game-state/*. Columns: x/y/x2/y2, Receiver, keypass (=210, Opta qualifier), bigchance (=214), Shot, XGTOT (per-shot xG, model unknown), rough xg1–4, possession/sequence fields, game_state, Settled/Transition, Opta-style Qualifier columns. Only 2026-27. Validated: scores match football-data for all 126 comparable matches; Spurs 1-1 Arsenal 23 shots = 13+10; rosters agree with FPL. Unknown owner and provenance (looks like a rehosted Opta feed), so ask before bulk-pulling, and pace requests.
- **football-data.co.uk: works** (redirects; use -L). Results, shots, odds; no xG/xA.
- **Blocked (403):** FBref, Sofascore API, WhoScored (Cloudflare bot protection; not worth circumventing).

## FotMob scraping

Tested 2026-12-11. Use only the stdlib (urllib + re + json + gzip). The server has numpy 1.24 and pandas 1.5 (Python 3.8), no scipy.

- **The API is blocked:** /api/data/* returns 401 without a signed x-mas header. Don't bother with it.
- **Works:** fetch the HTML with a browser User-Agent and parse `<script id="__NEXT_DATA__">` JSON → props.pageProps. GOTCHA: the tag carries extra attributes (`type=... crossorigin="anonymous"`), so match `<script id="__NEXT_DATA__"[^>]*>`.
- **Fixtures:** `https://www.fotmob.com/leagues/{id}/matches/{slug}?season=2021-2022` → pageProps.fixtures.allMatches (id, home/away name and id, status.utcTime, status.finished, status.scoreStr). League IDs: PL 47, Europa League 73. Typical IDs to verify: LaLiga 87, Bundesliga 54, Serie A 55, Ligue 1 53. Man Utd team id 10260.
- **Match:** use `https://www.fotmob.com/match/{matchId}`. GOTCHA: the fixture pageUrl `/matches/team-vs-team/{code}#id` is shared by all meetings of that pair, and the #fragment isn't sent, so it returns the MOST RECENT meeting (a ?matchId= query also fails).
- **Shots:** pageProps.content.shotmap.shots: x, y, min, minAdded, period, teamId, playerId, playerName, eventType (Goal/Miss/AttemptSaved/Post), isBlocked, isOnTarget, expectedGoals, expectedGoalsOnTarget, shotType (RightFoot/LeftFoot/Header), situation (RegularPlay, FastBreak, SetPiece, FromCorner, FreeKick, ThrowInSetPiece, Penalty), goalCrossedY/Z, isSavedOffLine, keeperId, isOwnGoal.
- GOTCHA: isOnTarget is TRUE for blocked shots. Real on target = isOnTarget and not isBlocked.
- **No pass→shot link:** shot objects have no assister/key-pass field, and `playerStats[id].shotmap` is just that player's own shots. Only goals carry the assister (matchFacts.events: assistPlayerId, assistStr). For xG-assisted, join to the Pulselive commentary (above) or use the Understat archive.
- **playerStats per player per match:** sections top_stats/attack/defense/duels (some players lack top_stats). Top stats include Goals, Assists, xG, xGOT, xA, xG+xA, Chances created, Big chances created, Total shots, Accurate passes, FotMob rating, Minutes. Attack: touches, touches in box, dribbles, crosses, long balls, npxG. Keys are display names; each stat is {value, type[, total]}.
- **Season stat lists (works, no auth):** the league stats page `https://www.fotmob.com/leagues/47/stats/premier-league?season=2024-2025` → pageProps.stats.players/teams, each with a `fetchAllUrl` like `https://data.fotmob.com/stats/47/season/23685/expected_assists.json`. Season ids: 22-23 17664, 24-25 23685, 25-26 27110. JSON → TopLists[0].StatList: every player with a nonzero value (ParticipantName, ParticiantId [sic], TeamId, StatValue, SubStatValue, MinutesPlayed, MatchesPlayed). Stat names: goal_assist, expected_assists (SubStatValue = assists), expected_goals, total_att_assist (chances created), expected_goals_team. Values are rounded to 0.1. The page's table gives league goals.
- **League totals:** 22-23 goals 1084, assists 727, xA 670; 24-25 goals 1115, team xG 1098, assists 804, xA 716; 25-26 goals 1045, assists 690, xA 686.
- **Other content:** matchFacts.events (Goal w/ assist + newScore, Card, Substitution, AddedTime, Half), stats, lineup, momentum (EMPTY/false for 2021 matches), general, header (teams, scores). Drop liveticker/buzz/h2h/table when storing.
- **Coverage:** shot maps with xG confirmed for 2021-22 (Man Utd 4-1 Newcastle, id 3609966) and all of Utd's 25-26. Seasons before 2021-22 are untested.
- **Size:** a full page is ~1MB. Store a trimmed gzip JSON per match.
