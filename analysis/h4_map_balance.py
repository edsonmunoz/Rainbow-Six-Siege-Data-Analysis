"""Hypothesis 4: map attacker/defender balance by match rank.

Round winner = winrole (present even when a team is missing). One row per round.
Metrics:
  - attacker win rate per map and match rank (heatmap).
  - overall attacker win rate per rank, and its average distance from 50% per map.
  - map spread per rank: average distance of each map's attacker win rate from that rank's
    overall attacker win rate. This isolates map-specific imbalance from the overall
    attacker/defender shift between ranks. It is compared with the distance expected from
    chance alone given each map's number of rounds (sqrt(2/pi) * sqrt(p(1-p)/n), the mean
    absolute error of a sample proportion). If higher ranks exploit map imbalances, the
    spread between maps should grow beyond chance.

Writes analysis/output/h4_map_winrates.csv, h4_map_imbalance.csv and three charts.
"""
import math

import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

import common as c

SQL = f"""
WITH {c.MATCH_RANK_CTE},
rounds AS (
    SELECT platform, matchid, dateid, roundnumber,
           ANY_VALUE(mapname) AS mapname,
           ANY_VALUE(winrole) AS winrole
    FROM {c.SRC}
    GROUP BY platform, matchid, dateid, roundnumber
)
SELECT mr.rank_num, r.mapname,
       COUNT(*)                                        AS rounds,
       100.0 * AVG((r.winrole = 'Attacker')::INT)      AS attacker_win_pct
FROM rounds r JOIN match_rank mr USING (platform, matchid, dateid)
GROUP BY mr.rank_num, r.mapname
ORDER BY mr.rank_num, r.mapname;
"""


def main():
    c.setup_dirs()
    df = c.add_rank_names(c.query(SQL))
    df.to_csv(c.OUT_DIR / "h4_map_winrates.csv", index=False)

    df = df[df["rank_num"] > 0]  # Unranked (77 matches) too few
    ranks = [r for r in c.RANKS if r in set(df["rank"])]

    # imbalance per rank vs. chance
    rows = []
    for rank in ranks:
        d = df[df["rank"] == rank]
        p = d["attacker_win_pct"] / 100
        overall = (p * d["rounds"]).sum() / d["rounds"].sum()
        chance = (np.sqrt(2 / math.pi) * np.sqrt(p * (1 - p) / d["rounds"])).mean() * 100
        rows.append({"rank": rank, "rounds": int(d["rounds"].sum()), "maps": len(d),
                     "avg_attacker_win_pct": overall * 100,
                     "avg_distance_from_50": (p - 0.5).abs().mean() * 100,
                     "map_spread": (p - overall).abs().mean() * 100,
                     "expected_from_chance": chance})
    imb = pd.DataFrame(rows)
    imb.to_csv(c.OUT_DIR / "h4_map_imbalance.csv", index=False)
    print(imb.round(2).to_string(index=False))

    # heatmap: maps x ranks, diverging around 50%
    pivot = df.pivot(index="mapname", columns="rank", values="attacker_win_pct")[ranks]
    pivot = pivot.loc[pivot.mean(axis=1).sort_values(ascending=False).index]
    span = max(abs(pivot.values - 50).max(), 5)
    cmap = mcolors.LinearSegmentedColormap.from_list("div", c.DIVERGING)
    fig, ax = c.new_chart("Attacker win rate by map and rank",
                          "Share of rounds won by attackers. Red = attacker-favored, blue = "
                          "defender-favored, gray = even.",
                          size=(9, 8))
    ax.yaxis.grid(False)
    ax.spines["bottom"].set_visible(False)
    im = ax.imshow(pivot.values, cmap=cmap, vmin=50 - span, vmax=50 + span, aspect="auto")
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            v = pivot.values[i, j]
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=8,
                    color="white" if abs(v - 50) > span * 0.6 else c.TEXT)
    n_by_rank = df.groupby("rank")["rounds"].sum()
    ax.set_xticks(range(len(ranks)))
    ax.set_xticklabels([f"{r}\n{n_by_rank[r]:,}" for r in ranks], fontsize=9, color=c.TEXT_2)
    ax.set_xlabel("Rounds per rank", fontsize=9, color=c.TEXT_2)
    ax.set_yticks(range(len(pivot)))
    ax.set_yticklabels([m.replace("_", " ").title() for m in pivot.index], fontsize=9, color=c.TEXT_2)
    cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.02)
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=c.TEXT_2, length=0, labelsize=8)
    cb.set_label("Attacker win rate (%)", color=c.TEXT_2, fontsize=9)
    c.save(fig, "h4_map_heatmap.png")

    fig, ax = c.new_chart("How much maps differ from each other, by rank",
                          "Avg distance of each map's attacker win rate from the rank's overall rate, "
                          "vs. what chance alone would give.")
    imb["rank_num"] = range(1, len(imb) + 1)
    c.line(ax, imb, "map_spread", c.SERIES[0], name="Observed", fmt="{:.2f} pts")
    c.line(ax, imb, "expected_from_chance", c.SERIES[1], name="Expected from chance",
           fmt="{:.2f} pts", below=True)
    c.rank_axis(ax, imb, "rounds", "Rounds")
    ax.set_ylabel("Avg distance from rank's rate (pct points)", color=c.TEXT_2)
    ax.set_ylim(0, max(imb["map_spread"].max(), imb["expected_from_chance"].max()) * 1.3)
    ax.legend(frameon=False, loc="upper left", labelcolor=c.TEXT)
    c.save(fig, "h4_map_spread.png")

    fig, ax = c.new_chart("Attackers win less as rank rises",
                          "Share of all rounds won by attackers, all maps combined.")
    c.line(ax, imb, "avg_attacker_win_pct", c.SERIES[0])
    c.rank_axis(ax, imb, "rounds", "Rounds")
    ax.axhline(50, color=c.AXIS, linewidth=1, linestyle="--", zorder=2)
    ax.annotate("50% (even)", (len(imb) - 1, 50), textcoords="offset points", xytext=(0, 4),
                ha="right", fontsize=8, color=c.TEXT_2)
    ax.set_ylabel("Rounds won by attackers", color=c.TEXT_2)
    ax.set_ylim(40, 60)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    c.save(fig, "h4_attacker_win_rate.png")
    print(f"\nCharts saved to {c.FIG_DIR}")


if __name__ == "__main__":
    main()
