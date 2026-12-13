"""Hypothesis 5: close matches vs. blowouts by match rank.

Round winner = the team with haswon = 1; if only the losing team is present, the other team won.
Only matches whose last round is 4, 5, 6, 8 or 9 (complete matches; see README).
  - Blowout = final score 4-0 or 4-1.
  - Close   = won by one round. With the filter above, that is 5-4 (4-3 can't happen under
    overtime rules).

Writes analysis/output/h5_close_matches.csv and two charts to analysis/figures/.
"""
import common as c

SCORES = ["4-0", "4-1", "4-2", "5-3", "5-4"]

SQL = f"""
WITH {c.MATCH_RANK_CTE},
team_round AS (
    SELECT platform, matchid, dateid, roundnumber, team, MAX(haswon) AS won
    FROM {c.SRC}
    GROUP BY platform, matchid, dateid, roundnumber, team
),
rounds AS (
    SELECT platform, matchid, dateid, roundnumber,
           COALESCE(MAX(team) FILTER (WHERE won = 1), 1 - MAX(team)) AS winner
    FROM team_round
    GROUP BY platform, matchid, dateid, roundnumber
),
matches AS (
    SELECT platform, matchid, dateid,
           MAX(roundnumber)                     AS last_round,
           COUNT(*) FILTER (WHERE winner = 0)   AS wins0,
           COUNT(*) FILTER (WHERE winner = 1)   AS wins1
    FROM rounds
    GROUP BY platform, matchid, dateid
),
scored AS (
    SELECT m.*, mr.rank_num,
           GREATEST(wins0, wins1) || '-' || LEAST(wins0, wins1) AS score
    FROM matches m JOIN match_rank mr USING (platform, matchid, dateid)
    WHERE last_round IN (4, 5, 6, 8, 9)
)
SELECT rank_num, score, COUNT(*) AS matches
FROM scored
GROUP BY rank_num, score
ORDER BY rank_num, score;
"""


def main():
    c.setup_dirs()
    raw = c.add_rank_names(c.query(SQL))
    table = raw.pivot(index=["rank_num", "rank"], columns="score", values="matches").fillna(0)
    other = [s for s in table.columns if s not in SCORES]
    table["matches"] = table.sum(axis=1).astype(int)
    pct = table[SCORES].div(table["matches"], axis=0) * 100
    pct.columns = [f"pct_{s}" for s in SCORES]
    df = table[["matches"]].join(pct)
    df["pct_other_scores"] = table[other].sum(axis=1) / table["matches"] * 100 if other else 0.0
    df["pct_blowout"] = df["pct_4-0"] + df["pct_4-1"]
    df["pct_close"] = df["pct_5-4"]
    df = df.reset_index()
    df.to_csv(c.OUT_DIR / "h5_close_matches.csv", index=False)
    print(df.round(2).to_string(index=False))
    if other:
        print(f"\nOther scores present (left out of the score chart): {other}")

    plot = df[df["matches"] >= c.MIN_MATCHES_TO_PLOT].reset_index(drop=True)
    note = "Unranked (77 matches) not plotted: too few."

    fig, ax = c.new_chart("Blowouts and close matches by rank",
                          "Blowout = 4-0 or 4-1; close = 5-4. Complete matches only "
                          "(last round 4-6, 8 or 9). " + note)
    c.line(ax, plot, "pct_blowout", c.SERIES[0], name="Blowout (4-0, 4-1)")
    c.line(ax, plot, "pct_close", c.SERIES[1], name="Close (5-4)", below=True)
    c.rank_axis(ax, plot, "matches", "Matches")
    ax.set_ylabel("Share of matches", color=c.TEXT_2)
    ax.set_ylim(0, max(plot["pct_blowout"].max(), plot["pct_close"].max()) * 1.25)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.legend(frameon=False, loc="upper right", labelcolor=c.TEXT)
    c.save(fig, "h5_blowout_close.png")

    # 100% stacked bars of final scores per rank (2px white gaps between segments)
    fig, ax = c.new_chart("Final scores by rank",
                          "Share of complete matches ending in each final score; other scores (1-2%, from "
                          "surrenders or missing rounds) not shown. " + note)
    x = range(len(plot))
    bottom = [0.0] * len(plot)
    for score, color in zip(SCORES, c.SERIES):
        vals = plot[f"pct_{score}"].tolist()
        ax.bar(x, vals, bottom=bottom, color=color, width=0.6, label=score,
               edgecolor="white", linewidth=2, zorder=3)
        for i, (v, b) in enumerate(zip(vals, bottom)):
            if v >= 6:
                ax.text(i, b + v / 2, f"{v:.0f}%", ha="center", va="center", fontsize=8,
                        color="#0b0b0b" if color == "#f2a600" else "white")
        bottom = [b + v for b, v in zip(bottom, vals)]
    c.rank_axis(ax, plot, "matches", "Matches")
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0), labelcolor=c.TEXT,
              title="Final score", title_fontsize=9, reverse=True)
    c.save(fig, "h5_final_scores.png")
    print(f"\nCharts saved to {c.FIG_DIR}")


if __name__ == "__main__":
    main()
