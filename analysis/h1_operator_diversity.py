"""Hypothesis 1: operator diversity by match rank.

Metrics per match rank:
  - entropy_bits: Shannon entropy of all operator picks (higher = picks spread over more operators).
    The maximum for 35 operators is log2(35) = 5.13 bits.
  - top5_share: share of picks that go to that rank's 5 most-picked operators.
  - distinct_ops_r1_4: distinct operators a team uses across rounds 1-4. Every included match
    lasts at least 4 rounds, so this compares teams over the same number of rounds
    (2 attack + 2 defense), regardless of match length. Only teams with all 5 players in each of
    rounds 1-4 (20 rows), so teams with missing players don't look less varied.

Writes analysis/output/h1_operator_diversity.csv and two charts to analysis/figures/.
"""
import common as c

SQL = f"""
WITH {c.MATCH_RANK_CTE},
picks AS (
    SELECT mr.rank_num, d.operator, COUNT(*) AS n
    FROM {c.SRC} d JOIN match_rank mr USING (platform, matchid, dateid)
    GROUP BY mr.rank_num, d.operator
),
entropy AS (
    SELECT rank_num,
           -SUM((n / total) * LOG2(n / total)) AS entropy_bits,
           SUM(n) FILTER (WHERE pick_rank <= 5) / ANY_VALUE(total) AS top5_share,
           ANY_VALUE(total) AS picks
    FROM (SELECT *, SUM(n) OVER (PARTITION BY rank_num) AS total,
                 ROW_NUMBER() OVER (PARTITION BY rank_num ORDER BY n DESC) AS pick_rank
          FROM picks)
    GROUP BY rank_num
),
team_early AS (
    SELECT platform, matchid, dateid, team,
           COUNT(DISTINCT operator)    AS distinct_ops,
           COUNT(DISTINCT roundnumber) AS rounds_seen,
           COUNT(*)                    AS player_rounds
    FROM {c.SRC}
    WHERE roundnumber <= 4
    GROUP BY platform, matchid, dateid, team
    HAVING rounds_seen = 4 AND player_rounds = 20
),
variety AS (
    SELECT mr.rank_num, AVG(te.distinct_ops) AS distinct_ops_r1_4, COUNT(*) AS teams
    FROM team_early te JOIN match_rank mr USING (platform, matchid, dateid)
    GROUP BY mr.rank_num
),
matches AS (
    SELECT rank_num, COUNT(*) AS matches FROM match_rank GROUP BY rank_num
)
SELECT m.rank_num, m.matches, e.picks, e.entropy_bits, 100 * e.top5_share AS top5_share,
       v.teams, v.distinct_ops_r1_4
FROM matches m JOIN entropy e USING (rank_num) JOIN variety v USING (rank_num)
ORDER BY m.rank_num;
"""


def main():
    c.setup_dirs()
    df = c.add_rank_names(c.query(SQL))
    df.to_csv(c.OUT_DIR / "h1_operator_diversity.csv", index=False)
    print(df.round(3).to_string(index=False))

    plot = df[df["matches"] >= c.MIN_MATCHES_TO_PLOT].reset_index(drop=True)
    note = "Unranked (77 matches) not plotted: too few."

    fig, ax = c.new_chart("Higher ranks concentrate on fewer operators",
                          "Share of all operator picks that go to that rank's 5 most-picked "
                          "operators (of 35). " + note)
    c.line(ax, plot, "top5_share", c.SERIES[0])
    c.rank_axis(ax, plot, "picks", "Operator picks (player-rounds)")
    ax.set_ylabel("Picks going to the top 5 operators", color=c.TEXT_2)
    ax.set_ylim(0, 50)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    c.save(fig, "h1_top5_share.png")

    fig, ax = c.new_chart("Higher-ranked teams use slightly fewer operators",
                          "Average distinct operators per team across rounds 1-4 (2 attack + 2 defense, "
                          "max 20), teams with all 5 players in each round. " + note)
    c.line(ax, plot, "distinct_ops_r1_4", c.SERIES[0], fmt="{:.2f}")
    c.rank_axis(ax, plot, "teams", "Teams with 5 players in each of rounds 1-4")
    ax.set_ylabel("Distinct operators", color=c.TEXT_2)
    ax.set_ylim(0, 20)
    c.save(fig, "h1_distinct_operators.png")
    print(f"\nCharts saved to {c.FIG_DIR}")


if __name__ == "__main__":
    main()
