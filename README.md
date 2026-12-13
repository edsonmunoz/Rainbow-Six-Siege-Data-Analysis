# Rainbow Six Siege Data Analytics Project

Original Dataset: [R6 Data](https://www.kaggle.com/datasets/maxcobra/rainbow-six-siege-s5-ranked-dataset?select=datadump_s5-008.csv).

## Hypotheses
As players ascend in rank, their approaches become more methodical, coordinated, and strategically consistent.

1. **Operator diversity:** Higher-ranked players use more operators to execute a plan rather than sticking to one, showing up as higher variance in operator selection in the upper ranks.
2. **Round duration:** Higher-ranked players use their time more intentionally, showing up as lower variance in round duration and fewer rounds ending in a defensive win by timeout.
3. **Team integrity:** Higher ranks show little variance in team size (no early quits, no 4v5s, no games without teammates), since these players rely on team integrity to win matches.
4. **Map attacker/defender balance:** Attacker vs. defender differences become exaggerated on maps; if a map has a built-in disadvantage, higher ranks take full advantage and it is reflected in match outcomes.
5. **Close matches:** Fewer blowouts at higher ranks, with fewer matches ending in lopsided defeats (4-0 or 4-1) and more ending in 5-4 overtime wins, reflecting a similar skill ceiling and use of strategy.

Results for each hypothesis are under [Results](#results).

## Cleaning steps
The SQL files in `sql/` clean the data in order. All paths are relative to this folder.

**To rebuild the data:**
1. Download the Kaggle CSVs (22 files) into `data/raw/`, or make `data/raw` a link to the folder that holds them (`ln -s /path/to/csvs data/raw`).
2. Run `python run_pipeline.py` (all steps, about 4–5 minutes) or `python run_pipeline.py 02 03` (only those steps). It works from any directory.
3. Run any script in `analysis/` (e.g. `python analysis/h1_operator_diversity.py`) to rebuild its CSV and charts.

`data/` is not committed (the files are up to ~1 GB, over GitHub's limit).

| Step | File | Output (`data/`) | Rows |
|---|---|---|---|
| 00 | `sql/00_csv_merge.sql` | `combined.parquet` | 85,939,712 |
| 01 | `sql/01_drop_attachments.sql`: drop 8 weapon attachment columns | `dropped_attachments.parquet` | 85,939,712 |
| 02 | `sql/02_bomb_no_long_rounds.sql`: Bomb only, drop matches with a round over 282s | `bomb_no_long_rounds.parquet` | 21,372,049 |
| 03 | `sql/03_deduplicate.sql`: remove exact duplicate rows (1,534), and keep one row where a regular operator appears twice on a team (8) | `deduplicated.parquet` | 21,370,507 |

## Dataset Notes

- **Season context:** The data is from Season 5 (Year 2 Season 1). At that time, spectating was only allowed in custom matches, and ranked play spanned all game modes (not just Bomb).

- **Clearance level:** Ranked play required clearance level 20, but the data contradicts this. 2,258,568 player-round rows (2.6%) have `clearancelevel` below 20, including 35,074 at level 0, across 328,110 matches (about 21%). Those matches look ranked: about 48% go past round 5 (only possible in ranked), most rounds have just one low-level player, and many of those players have a real rank (Gold, Silver, even Diamond). `clearancelevel` may not reflect the player's level at match time. **Do not use clearance level to separate ranked from casual matches**; a match that goes past round 5 is ranked, and matches of 5 or fewer rounds can't be classified from this data.

- **Match IDs are not unique:** The same `matchid` can appear on different platforms, and on the same platform on different days (`matchid` is a 32-bit value). Always identify a match by `(platform, matchid, dateid)`, and a round by `(platform, matchid, dateid, roundnumber)`, when grouping or joining. With this key, no match spans more than one map or game mode and no round has more than 10 rows.

- **Round length:** The round timer was 3:45 (225s) in ranked and 4:45 (285s) in casual. Rounds can run past the timer:
  - **Bomb:** a planted defuser adds at most 52.5s, so a Bomb round should never exceed 277.5s in ranked or 337.5s in casual.
  - **Hostage / Secure Area:** the round continues with no limit while the objective is contested.
  - Rounds over these limits in Bomb are most likely custom matches. Duration alone can't flag custom matches in Hostage or Secure Area.
- **One duration per round:** `roundduration` is stored on every player's row and the copies don't always agree. About 89% of rounds agree exactly and about 11% differ by 1s, but a small tail differs by much more, where one player's row has a bad duration. Use the **median** across players: `MEDIAN(roundduration)` over `(platform, matchid, dateid, roundnumber)`. Using `MAX` copies a single bad value onto the whole round: it flags 5,906 Bomb rounds as too long, compared with 1,565 using the median.
- **Long Bomb rounds (cutoff 282s):** The calculated limit is 277.5s, but the data shows the real limit is about **282s**: round counts fall off smoothly up to 282s and then drop sharply (74 rounds at 282s, 18 at 283s). Using the median, **449** Bomb rounds (0.02%) run past 282s, spread over 417 matches (almost always one per match). Their rate is flat across ranks (0.016–0.031%), so they look like timing errors rather than custom matches. **Handling:** step `02` drops every match that has a round over 282s (417 matches, 21,571 rows), so that no match is left with gaps in its rounds.
- **Rounds per match:** Casual matches had at most 5 rounds; ranked matches had at most 9.
- **Sides alternate:** Teams swap between attack and defense every round.

## Filtering per hypothesis
The cleaned data (`deduplicated.parquet`) keeps every remaining row. Data that is incomplete for one metric but fine for another is filtered inside each hypothesis's analysis, not removed from the dataset.

**Known incomplete data:**
- **Rounds missing a whole team:** 1,273 rounds (0.06%) across 963 matches have rows for only one team. `haswon` never contradicts itself (no round has both teams winning or both losing), so these rounds only look inconsistent because the other team is absent. 867 of those matches have just one such round; 100 matches have only one team in every round. These matches also have fewer players in their complete rounds (8.32 vs. 9.37 on average) and fewer rounds (4.66 vs. 5.79).

**Match rank:** 93% of matches have players of mixed ranks. Each player row is scored Copper = 1, Bronze = 2, Silver = 3, Gold = 4, Platinum = 5, Diamond = 6, and a match's rank is the rounded average over its rows (`ROUND(AVG(...))`, so halves round up). Rows are player-rounds, so a player who played more rounds counts slightly more.

**Unranked players are left out of the average:** Unranked usually means a player still in placement matches, not a low-skill player. Counting them as 0 would have lowered the match rank by a tier in 82,573 matches (21%). A match with only Unranked players is ranked Unranked (0).

| Match rank | Matches | % |
|---|---|---|
| Unranked | 77 | 0.02% |
| Copper | 36,424 | 9.25% |
| Bronze | 52,231 | 13.27% |
| Silver | 95,013 | 24.14% |
| Gold | 153,098 | 38.89% |
| Platinum | 54,237 | 13.78% |
| Diamond | 2,565 | 0.65% |

**Filters by hypothesis:**
| Hypothesis | Filter |
|---|---|
| 1. Operator diversity | None needed: every row is a valid operator pick. |
| 2. Round duration | One duration per round (`MEDIAN`). Missing players or teams don't affect it. |
| 3. Team integrity | Leave out rounds missing a whole team: a missing team means missing data, not 0 players. **Early quit:** players can't be traced and can leave and rejoin, so quitting is measured per team. A team's baseline is its player count in round 2 (round 1 is a buffer for inaccurate tracking); the team counts as quitting early if any later round has fewer players than the baseline. Needs round 2 and at least one later round. |
| 4. Map attacker/defender balance | Use `winrole` for the round winner; it is present even when a team is missing. |
| 5. Close matches | Use `haswon` to score each round (if only the losing team is present, the other team won). **Blowout** = final score 4-0 or 4-1. Keep only matches whose last round is 4, 5, 6, 8 or 9 (98.6% of matches); leave out matches ending at rounds 1–3 or 7 (see below). |

**How matches end** (first to 4, overtime at 3-3 to 5):
| Last round | % of matches | % surrender | Most common score | Notes |
|---|---|---|---|---|
| 1–2 | 1.12% | 0% | 1-0, 2-0 | Not surrenders, nearly full lobbies: the data stops early (cut off or not recorded). Incomplete. |
| 3 | 1.14% | 50.3% | 3-0 | Half are surrenders at 0-2; the losing team is short-handed more often (56.8%). |
| 4–6 | 74.72% | 0.8–3.8% | 4-0, 4-1, 4-2 | Normal wins. |
| 7 | 0.16% | 16.7% | 4-3 | 4-3 can't happen under overtime rules, so most are cut off; some are surrenders. |
| 8–9 | 22.86% | 0.4–1.0% | 5-3, 5-4 | Normal overtime wins. |

**Rounds with fewer than 10 players:** 43% of rounds. Missing players can't be told apart from players who weren't captured, so hypothesis 3 uses the early-quit rule above rather than raw player counts.

## Results
Each hypothesis has a script in `analysis/` (shared settings in `analysis/common.py`). Each script writes a CSV to `analysis/output/` and charts to `analysis/figures/`. Unranked matches (77) are in the CSVs but too few to plot.

| Hypothesis | Verdict | Main finding |
|---|---|---|
| 1. Operator diversity | **Not supported (opposite)** | Higher ranks concentrate on fewer operators: the top 5 take 27.7% of picks at Copper, 38.0% at Diamond. |
| 2. Round duration | **Partly supported** | Round-time spread falls slightly (std dev 41.0s → 37.4s), but defender timeout wins don't fall (6.3% → 6.5%). |
| 3. Team integrity | **Supported** (under the tracking assumption) | Rounds below the round-2 player count fall from 24.5% at Copper to 9.0% at Diamond. |
| 4. Map balance | **Not supported** | Maps differ from each other about as much at every rank; the overall side balance shifts from attackers (52.9%) to defenders (48.4%). |
| 5. Close matches | **Supported** | Blowouts fall from 54.2% to 43–45%; 5-4 matches rise from 8.2% to 12–13%. |

### Hypothesis 1: Operator diversity (not supported; the opposite)
Script: `analysis/h1_operator_diversity.py`.

| Match rank | Operator picks | Entropy (bits, max 5.13) | Top-5 share of picks | Teams (5 players in rounds 1–4) | Distinct operators per team, rounds 1–4 |
|---|---|---|---|---|---|
| Copper | 1,784,204 | 4.865 | 27.7% | 31,944 | 13.53 |
| Bronze | 2,722,333 | 4.850 | 26.9% | 58,831 | 13.38 |
| Silver | 5,093,443 | 4.815 | 28.1% | 115,615 | 13.30 |
| Gold | 8,522,754 | 4.735 | 32.1% | 201,720 | 13.20 |
| Platinum | 3,099,210 | 4.611 | 36.6% | 73,921 | 13.03 |
| Diamond | 145,090 | 4.565 | 38.0% | 3,464 | 13.02 |

- Higher ranks pick from a **narrower** set of operators: entropy falls and the top 5 operators take a growing share. This looks like players converging on the strongest operators (the meta), not trying more.
- A team's own variety over rounds 1–4 is nearly flat and slightly lower at higher ranks (13.5 → 13.0 distinct operators out of 20 picks). Only teams with all 5 players in each of rounds 1–4 are counted, so missing players don't lower the count.

Charts: `h1_top5_share.png`, `h1_distinct_operators.png`.

### Hypothesis 2: Round duration (partly supported)
Script: `analysis/h2_round_duration.py`. One duration per round (median across players). The data has no "time expired" reason: **`BombExploded` is the defenders' timeout win**. It is always won by defenders and never ends before 230s (median 232s). That also explains the ~282s limit: 230s timer + 52.5s defuser.

| Match rank | Rounds | Avg duration | Std dev | Std dev without timeouts | Defender timeout wins |
|---|---|---|---|---|---|
| Copper | 202,461 | 176.1s | 41.0s | 39.6s | 6.3% |
| Bronze | 295,672 | 179.5s | 40.4s | 39.3s | 6.5% |
| Silver | 544,740 | 183.1s | 40.0s | 39.1s | 6.8% |
| Gold | 897,765 | 187.6s | 39.1s | 38.5s | 7.0% |
| Platinum | 323,840 | 191.4s | 37.9s | 37.6s | 7.0% |
| Diamond | 15,138 | 190.9s | 37.4s | 37.0s | 6.5% |

- Round times are slightly more consistent at higher ranks (std dev down about 9%), and rounds are longer on average (176s → 191s), which fits slower, more deliberate play.
- Defender timeout wins don't fall; they rise slightly from Copper to Platinum. That part of the hypothesis isn't supported.

Charts: `h2_duration_sd.png`, `h2_defender_timeouts.png`.

### Hypothesis 3: Team integrity (supported, under the assumptions below)
Script: `analysis/h3_early_quit.py` (writes `analysis/output/h3_early_quit.csv` and the charts in `analysis/figures/`). Results are reported two ways:
- **Cleaned data:** every team with a round-2 player count and at least one later round.
- **Full 5v5 start:** only matches where both teams have 5 players in round 2, so the baseline is a confirmed full lobby.

| Match rank | Teams (cleaned / full) | Avg match rounds | % teams quit (cleaned / full) | % rounds below round-2 count (cleaned / full) | % teams in a full start |
|---|---|---|---|---|---|
| Unranked | 142 / 78 | 5.31 | 27.5% / 24.4% | 15.3% / 13.0% | 54.9% |
| Copper | 71,848 / 29,746 | 5.61 | 38.8% / 42.0% | 24.5% / 26.2% | 41.4% |
| Bronze | 103,170 / 57,724 | 5.71 | 30.2% / 31.7% | 17.4% / 18.0% | 56.0% |
| Silver | 187,660 / 114,028 | 5.79 | 26.4% / 27.5% | 14.3% / 14.5% | 60.8% |
| Gold | 302,782 / 202,048 | 5.91 | 22.4% / 23.6% | 11.0% / 11.4% | 66.7% |
| Platinum | 107,354 / 75,464 | 6.02 | 21.0% / 22.2% | 9.4% / 9.9% | 70.3% |
| Diamond | 5,062 / 3,552 | 5.96 | 20.9% / 21.4% | 9.0% / 9.2% | 70.2% |

- Early quitting falls steadily with rank in both views. The length-adjusted measure (% of rounds below the round-2 count) drops from about 25% at Copper to 9% at Diamond, roughly 2.7×.
- Higher ranks play slightly longer matches (more chances to lose a player) and still quit less, so match length doesn't explain the trend.
- Lower ranks also start short-handed more often: only 41% of Copper teams are in a full 5v5 start, against 70% at Platinum and Diamond.
- Unranked has too few teams to interpret and is left out of the charts.

Charts: `analysis/figures/h3_rounds_below_start.png`, `h3_teams_quit.png`, `h3_full_start_share.png`.

### Hypothesis 4: Map attacker/defender balance (not supported)
Script: `analysis/h4_map_balance.py`. Round winner from `winrole`. 16 maps.

| Match rank | Rounds | Attacker win rate | Map spread (avg distance from rank's rate) | Expected from chance |
|---|---|---|---|---|
| Copper | 202,461 | 52.9% | 1.99 pts | 0.35 pts |
| Bronze | 295,672 | 51.6% | 2.23 pts | 0.29 pts |
| Silver | 544,740 | 50.8% | 2.21 pts | 0.22 pts |
| Gold | 897,765 | 49.5% | 2.10 pts | 0.17 pts |
| Platinum | 323,840 | 48.4% | 1.99 pts | 0.28 pts |
| Diamond | 15,138 | 48.5% | 2.38 pts | 1.30 pts |

- Maps really do differ (the spread is far above chance), but **by about the same amount at every rank**. Higher ranks don't exaggerate map imbalances. Diamond's slightly higher spread is within its larger chance noise (it has far fewer rounds).
- The larger effect is the **overall side balance**: attackers win 52.9% of rounds at Copper and 48.4% at Platinum. Defense gets relatively stronger as rank rises, on almost every map (see the heatmap; Bartlett U. goes from 49.3% to 41.2%).

Charts: `h4_map_heatmap.png`, `h4_map_spread.png`, `h4_attacker_win_rate.png`.

### Hypothesis 5: Close matches (supported)
Script: `analysis/h5_close_matches.py`. Round winner from `haswon` (if only the losing team is present, the other team won). Complete matches only (last round 4–6, 8 or 9). Blowout = 4-0 or 4-1; close = 5-4.

| Match rank | Matches | 4-0 | 4-1 | 4-2 | 5-3 | 5-4 | Blowout | Close |
|---|---|---|---|---|---|---|---|---|
| Copper | 35,414 | 25.0% | 29.2% | 25.2% | 10.7% | 8.2% | 54.2% | 8.2% |
| Bronze | 50,902 | 23.6% | 28.1% | 25.8% | 11.4% | 9.5% | 51.7% | 9.5% |
| Silver | 92,640 | 22.0% | 27.8% | 26.5% | 12.2% | 10.1% | 49.8% | 10.1% |
| Gold | 149,458 | 19.0% | 27.0% | 27.9% | 13.2% | 11.5% | 46.1% | 11.5% |
| Platinum | 53,117 | 16.9% | 26.3% | 28.9% | 13.8% | 12.7% | 43.2% | 12.7% |
| Diamond | 2,501 | 17.6% | 26.9% | 28.7% | 12.9% | 12.3% | 44.5% | 12.3% |

- Blowouts fall and close matches rise steadily with rank, flattening between Platinum and Diamond. 4-0 sweeps alone drop from 25% to about 17%.
- 1.3–1.7% of complete matches have other scores (e.g. 3-1, 3-2), from surrenders or missing rounds. They count toward the totals but aren't shown separately.

Charts: `h5_blowout_close.png`, `h5_final_scores.png`.

### Extra facts
Script: `analysis/extra_facts.py`. Rates are per pick (one player playing one round as that operator), so popular operators don't top the list just by being picked more. Full tables: `analysis/output/extra_operators.csv`, `extra_maps.csv`, `extra_kd_summary.csv`.

**Operators**
| Fact | Operator | Value |
|---|---|---|
| Most kills per round | Ash (attacker) | 0.86 |
| Fewest kills per round | Montagne (attacker) | 0.39 |
| Most total kills | Ash | 1,285,163 |
| Best kill/death ratio | Ash | 1.22 |
| Worst kill/death ratio | Montagne | 0.57 |
| Highest death rate | GSG9 Reserve | 77.5% of picks |
| Lowest death rate | Twitch | 65.5% of picks |
| Most total deaths | Jäger | 1,152,477 |

**Average K/D ratio** (total kills / total deaths)
| Group | Kills | Deaths | K/D |
|---|---|---|---|
| All players | 15,104,407 | 15,179,661 | **0.995** |
| Attackers | 7,770,250 | 7,343,391 | 1.058 |
| Defenders | 7,334,157 | 7,836,270 | 0.936 |

- The average K/D is just under 1. Every kill is someone's death, so the gap means some deaths have no enemy kill attached (for example suicides, team kills or environmental deaths).
- Attackers out-kill defenders (1.06 vs. 0.94), and 10 operators are above the average, 9 of them attackers. Jäger is the only defender above the average.

- **Ash mogs Montagne:** Ash gets 2.2× as many kills per round (0.86 vs. 0.39). Montagne is a shield operator built to protect and gather information, not to frag, so this is expected.
- Attackers dominate the top of the kill list: 8 of the top 9 are attackers. Jäger is the only defender in the top 9 (2nd, 0.80).
- Reserves sit near the bottom on kills and at the top on death rate (75–78%), as expected for the basic "recruit" operators.

**Maps**
| Fact | Map | Death rate (player-rounds ending in death) |
|---|---|---|
| Most deaths | Skyscraper | 71.7% |
| Fewest deaths | Bartlett U. | 70.4% |

- Maps barely differ: all 16 are within 1.3 points (70.4%–71.7%). The map affects who wins (hypothesis 4) much more than how deadly a round is.

Charts: `extra_operator_kills.png`, `extra_operator_kd.png`, `extra_map_deaths.png`.

## Assumptions
Decisions made during cleaning and analysis that the results depend on:

**Data and identifiers**
- A match is identified by `(platform, matchid, dateid)` and a round by `(platform, matchid, dateid, roundnumber)`. Verified: with this key no match spans more than one map or mode and no round has more than 10 rows.
- `team` (0/1) refers to the same group of players for the whole match, while `role` alternates each round. Not verifiable without player IDs.
- The data is mostly ranked: every mode reaches round 9, which only ranked allows. Matches of 5 rounds or fewer can't be classified as ranked or casual.
- `clearancelevel` is unreliable (players below level 20 appear in ranked matches) and isn't used.

**Game rules (Y2S1)**
- Ranked is first to 4 rounds, with overtime at 3-3 played to 5. Inferred from the data: the most common final scores are 4-0, 4-1, 4-2, 5-3 and 5-4.
- Bomb rounds can't run past about 282s. Derived from the data: timeout rounds end at about 230s, plus up to 52.5s for a planted defuser.
- `endroundreason = 'BombExploded'` is the defenders' timeout win, despite the label: it is always a Defender win and never ends before 230s.
- Reserve operators (GIGN, GSG9, SAS, SPETSNAZ, SWAT) can be picked by several players on a team; regular operators only once per team.

**Cleaning**
- Bomb only.
- Weapon attachment columns aren't needed. Dropping them made only 2 extra rows look identical.
- Each round's duration is the **median** across players, so a single player's bad value doesn't decide it.
- Matches with any round over 282s (417 matches) are timing errors or custom matches and are dropped.
- Exact duplicate rows are logging errors. A regular operator appearing twice on one team in a round is the same player logged twice; one row is kept (chosen by weapon/gadget name so the choice is repeatable).
- A round missing a whole team is missing data, not a team of 0 players.

**Analysis**
- Match rank is the rounded average of player ranks (Copper = 1 to Diamond = 6), with **Unranked players left out** because Unranked usually means placement matches. Rows are player-rounds, so players who played more rounds count slightly more.
- The round winner comes from `winrole` for side-based results (hypothesis 4) and from `haswon` for team-based scores (hypothesis 5; if only the losing team is present, the other team won). `haswon` never contradicts itself.
- **Hypothesis 1:** a team's operator variety is compared over rounds 1–4 only (every complete match lasts at least 4 rounds), using teams with all 5 players in each of those rounds.
- **Hypothesis 4:** map imbalance is measured around each rank's own attacker win rate, so the overall attacker/defender shift between ranks isn't counted as map imbalance.
- Matches ending at rounds 1–3 or 7 are incomplete or surrendered and are left out of hypothesis 5.
- **Hypothesis 3:**
  - Tracking quality is the same across ranks; this is the key assumption. Without player IDs, an unrecorded row can't be told apart from a player who left.
  - Round 2 is the baseline (round 1 is a buffer for inaccurate tracking).
  - A drop in any later round counts as quitting, even if the player rejoins.

## Remaining steps
1. **Write-up:** state the hypothesis 3 tracking assumption as a limitation alongside the results. Hypotheses 1 and 4 came out unsupported, which is a finding in itself: say so plainly, and present the side-balance shift (hypothesis 4) and operator concentration (hypothesis 1) as what the data shows instead.
