"""Hypothesis 2: round duration by match rank.

One duration per round = MEDIAN across players (see README).
Metrics per match rank:
  - avg_duration, sd_duration: mean and standard deviation of round duration (seconds).
  - pct_def_timeout: share of rounds the defenders win by running out the clock.
    The data has no "time expired" reason; `BombExploded` is the timeout: it is always a
    Defender win and never ends before 230s (230s timer; + 52.5s defuser = the ~282s limit).

Writes analysis/output/h2_round_duration.csv and two charts to analysis/figures/.
"""
import common as c

SQL = f"""
WITH {c.MATCH_RANK_CTE},
rounds AS (
    SELECT platform, matchid, dateid, roundnumber,
           MEDIAN(roundduration)     AS duration,
           ANY_VALUE(endroundreason) AS reason
    FROM {c.SRC}
    GROUP BY platform, matchid, dateid, roundnumber
)
SELECT mr.rank_num,
       COUNT(DISTINCT (r.platform, r.matchid, r.dateid))   AS matches,
       COUNT(*)                                            AS rounds,
       AVG(r.duration)                                     AS avg_duration,
       STDDEV(r.duration)                                  AS sd_duration,
       MEDIAN(r.duration)                                  AS median_duration,
       100.0 * AVG((r.reason = 'BombExploded')::INT)       AS pct_def_timeout,
       STDDEV(r.duration) FILTER (WHERE r.reason <> 'BombExploded') AS sd_duration_no_timeout
FROM rounds r JOIN match_rank mr USING (platform, matchid, dateid)
GROUP BY mr.rank_num
ORDER BY mr.rank_num;
"""


def main():
    c.setup_dirs()
    df = c.add_rank_names(c.query(SQL))
    df.to_csv(c.OUT_DIR / "h2_round_duration.csv", index=False)
    print(df.round(2).to_string(index=False))

    plot = df[df["matches"] >= c.MIN_MATCHES_TO_PLOT].reset_index(drop=True)
    note = "Unranked (77 matches) not plotted: too few."

    fig, ax = c.new_chart("Round-time spread by rank",
                          "Standard deviation of round duration (median across players per round). "
                          + note)
    c.line(ax, plot, "sd_duration", c.SERIES[0], name="All rounds", fmt="{:.1f}s")
    c.line(ax, plot, "sd_duration_no_timeout", c.SERIES[1], name="Without timeouts",
           fmt="{:.1f}s", below=True)
    c.rank_axis(ax, plot, "rounds", "Rounds")
    ax.set_ylabel("Std dev of round duration (s)", color=c.TEXT_2)
    ax.set_ylim(0, max(plot["sd_duration"].max(), plot["sd_duration_no_timeout"].max()) * 1.25)
    ax.legend(frameon=False, loc="lower right", labelcolor=c.TEXT)
    c.save(fig, "h2_duration_sd.png")

    fig, ax = c.new_chart("Defender timeout wins by rank",
                          "Rounds defenders win when the clock runs out (BombExploded). " + note)
    c.line(ax, plot, "pct_def_timeout", c.SERIES[0])
    c.rank_axis(ax, plot, "rounds", "Rounds")
    ax.set_ylabel("Rounds won by defender timeout", color=c.TEXT_2)
    ax.set_ylim(0, plot["pct_def_timeout"].max() * 1.3)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    c.save(fig, "h2_defender_timeouts.png")
    print(f"\nCharts saved to {c.FIG_DIR}")


if __name__ == "__main__":
    main()
