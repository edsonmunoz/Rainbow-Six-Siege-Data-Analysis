"""Hypothesis 3: early quitting by match rank.

Reports two views side by side:
  - Cleaned data: every team with a round-2 player count and at least one later round.
  - Full 5v5 start: only matches where both teams have 5 players in round 2.

Writes analysis/output/h3_early_quit.csv and three charts to analysis/figures/.
Definitions and assumptions are documented in the README.
"""
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = (ROOT / "data" / "deduplicated.parquet").as_posix()
FIG_DIR = ROOT / "analysis" / "figures"
OUT_DIR = ROOT / "analysis" / "output"

RANKS = ["Unranked", "Copper", "Bronze", "Silver", "Gold", "Platinum", "Diamond"]
MIN_TEAMS_TO_PLOT = 1000  # Unranked has only 142 teams, too few to plot

# Palette: categorical slots 1-2 of the reference palette, recessive text/grid inks
ALL_COLOR = "#257de0"   # cleaned data
FULL_COLOR = "#f47230"  # full 5v5 start
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"

QUERY = f"""
WITH team_round AS (
    SELECT platform, matchid, dateid, roundnumber, team, COUNT(*) AS players
    FROM read_parquet('{DATA}')
    GROUP BY platform, matchid, dateid, roundnumber, team
),
full_rounds AS (   -- leave out rounds missing a whole team
    SELECT t.*
    FROM team_round t
    JOIN (SELECT platform, matchid, dateid, roundnumber
          FROM team_round GROUP BY ALL HAVING COUNT(*) = 2)
    USING (platform, matchid, dateid, roundnumber)
),
team_match AS (    -- baseline = round-2 player count
    SELECT platform, matchid, dateid, team,
           MAX(players) FILTER (WHERE roundnumber = 2) AS baseline,
           MIN(players) FILTER (WHERE roundnumber > 2) AS min_after
    FROM full_rounds
    GROUP BY platform, matchid, dateid, team
    HAVING baseline IS NOT NULL AND min_after IS NOT NULL
),
rounds_below AS (  -- share of later rounds below the baseline (adjusts for match length)
    SELECT f.platform, f.matchid, f.dateid, f.team,
           AVG((f.players < tm.baseline)::INT) AS share_below
    FROM full_rounds f
    JOIN team_match tm USING (platform, matchid, dateid, team)
    WHERE f.roundnumber > 2
    GROUP BY ALL
),
match_info AS (    -- match rank = rounded average rank, Unranked left out
    SELECT platform, matchid, dateid,
           MAX(roundnumber) AS last_round,
           COALESCE(ROUND(AVG(CASE skillrank
               WHEN 'Copper' THEN 1 WHEN 'Bronze' THEN 2 WHEN 'Silver' THEN 3
               WHEN 'Gold' THEN 4 WHEN 'Platinum' THEN 5 WHEN 'Diamond' THEN 6 END)), 0)::INT AS rank_num
    FROM read_parquet('{DATA}')
    GROUP BY platform, matchid, dateid
),
flagged AS (
    SELECT tm.*, rb.share_below, mi.rank_num, mi.last_round,
           (tm.min_after < tm.baseline) AS quit,
           MIN(tm.baseline) OVER (PARTITION BY tm.platform, tm.matchid, tm.dateid) = 5
               AND COUNT(*) OVER (PARTITION BY tm.platform, tm.matchid, tm.dateid) = 2 AS full_start
    FROM team_match tm
    JOIN rounds_below rb USING (platform, matchid, dateid, team)
    JOIN match_info mi   USING (platform, matchid, dateid)
)
SELECT
    rank_num,
    COUNT(*)                                                         AS teams,
    AVG(last_round)                                                  AS avg_match_rounds,
    100.0 * AVG(quit::INT)                                           AS pct_teams_quit,
    100.0 * AVG(share_below)                                         AS pct_rounds_below,
    COUNT(*) FILTER (WHERE full_start)                               AS full_teams,
    100.0 * COUNT(*) FILTER (WHERE full_start) / COUNT(*)            AS pct_full_start,
    AVG(last_round) FILTER (WHERE full_start)                        AS full_avg_match_rounds,
    100.0 * AVG(quit::INT) FILTER (WHERE full_start)                 AS full_pct_teams_quit,
    100.0 * AVG(share_below) FILTER (WHERE full_start)               AS full_pct_rounds_below
FROM flagged
GROUP BY rank_num
ORDER BY rank_num;
"""


def style_axes(ax):
    ax.set_facecolor("white")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(TEXT_2)
    ax.tick_params(colors=TEXT_2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)


def rank_labels(df, n_col):
    return [f"{r}\n{n:,} teams" for r, n in zip(df["rank"], df[n_col])]


def two_series_chart(df, all_col, full_col, title, subtitle, ylabel, path):
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    fig.patch.set_facecolor("white")
    style_axes(ax)
    x = range(len(df))
    for col, color, name in ((all_col, ALL_COLOR, "Cleaned data"),
                             (full_col, FULL_COLOR, "Full 5v5 start")):
        ax.plot(x, df[col], color=color, linewidth=2, marker="o", markersize=8,
                markeredgecolor="white", markeredgewidth=2, label=name, zorder=3)
    # direct labels at both ends only: the higher series above its point, the lower one below
    for i in (0, len(df) - 1):
        hi, lo = sorted((all_col, full_col), key=lambda c: df[c].iloc[i], reverse=True)
        for col, dy, va in ((hi, 10, "bottom"), (lo, -10, "top")):
            ax.annotate(f"{df[col].iloc[i]:.1f}%", (i, df[col].iloc[i]),
                        textcoords="offset points", xytext=(0, dy), ha="center", va=va,
                        color=TEXT, fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{r}\n{a:,} / {f:,}" for r, a, f in
                        zip(df["rank"], df["teams"], df["full_teams"])],
                       fontsize=9, color=TEXT_2)
    ax.set_xlabel("Teams: cleaned data / full 5v5 start", fontsize=9, color=TEXT_2)
    ax.set_ylabel(ylabel, color=TEXT_2)
    ax.set_ylim(0, max(df[all_col].max(), df[full_col].max()) * 1.2)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.legend(frameon=False, loc="upper right", labelcolor=TEXT)
    fig.suptitle(title, x=0.06, ha="left", fontsize=13, color=TEXT, fontweight="bold")
    ax.set_title(subtitle, loc="left", fontsize=9, color=TEXT_2)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def full_start_chart(df, path):
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    fig.patch.set_facecolor("white")
    style_axes(ax)
    x = range(len(df))
    ax.bar(x, df["pct_full_start"], color=ALL_COLOR, width=0.6, zorder=3)
    for i, v in enumerate(df["pct_full_start"]):
        ax.annotate(f"{v:.1f}%", (i, v), textcoords="offset points", xytext=(0, 4),
                    ha="center", color=TEXT, fontsize=9)
    ax.set_xticks(list(x))
    ax.set_xticklabels(rank_labels(df, "teams"), fontsize=9, color=TEXT_2)
    ax.set_ylabel("Teams in a full 5v5 start", color=TEXT_2)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    fig.suptitle("Higher ranks start full lobbies more often", x=0.06, ha="left",
                 fontsize=13, color=TEXT, fontweight="bold")
    ax.set_title("Share of teams in matches where both teams have 5 players in round 2",
                 loc="left", fontsize=9, color=TEXT_2)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    df = duckdb.connect().execute(QUERY).df()
    df["rank"] = [RANKS[r] for r in df["rank_num"]]
    df.to_csv(OUT_DIR / "h3_early_quit.csv", index=False)
    print(df.round(2).to_string(index=False))

    plot = df[df["teams"] >= MIN_TEAMS_TO_PLOT].reset_index(drop=True)
    note = "Unranked (142 teams) not plotted: too few."

    two_series_chart(
        plot, "pct_rounds_below", "full_pct_rounds_below",
        title="Lower ranks lose players mid-match more often",
        subtitle="Share of rounds after round 2 where a team has fewer players than in round 2. " + note,
        ylabel="Rounds below round-2 player count",
        path=FIG_DIR / "h3_rounds_below_start.png",
    )
    two_series_chart(
        plot, "pct_teams_quit", "full_pct_teams_quit",
        title="Early quitting falls as rank rises",
        subtitle="Share of teams with fewer players than in round 2 in any later round. " + note,
        ylabel="Teams that quit early",
        path=FIG_DIR / "h3_teams_quit.png",
    )
    full_start_chart(plot, FIG_DIR / "h3_full_start_share.png")
    print(f"\nCharts saved to {FIG_DIR}")


if __name__ == "__main__":
    main()
