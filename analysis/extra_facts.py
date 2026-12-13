"""Extra facts: operator kills and deaths, and map deaths.

Rates are per pick (one player playing one round as that operator), so popular operators
don't top the list just by being picked more. Totals are in the CSVs too.
  - kills_per_round: average kills per pick.
  - death_rate: share of picks where the player died that round.
  - kd: total kills / total deaths.
  - average K/D: total kills / total deaths over all player-rounds, overall and by role.
Maps use the death rate per player-round, so rounds with missing players don't lower a map's
numbers.

Writes analysis/output/extra_operators.csv, extra_maps.csv, extra_kd_summary.csv and three charts.
"""
import matplotlib.patches as mpatches

import common as c

OPERATORS_SQL = f"""
SELECT operator,
       MODE(role)                       AS role,
       COUNT(*)                         AS picks,
       SUM(nbkills)                     AS kills,
       SUM(isdead)                      AS deaths,
       AVG(nbkills)                     AS kills_per_round,
       100.0 * AVG(isdead)              AS death_rate,
       SUM(nbkills) / SUM(isdead)       AS kd
FROM {c.SRC}
GROUP BY operator
ORDER BY kills_per_round DESC;
"""

MAPS_SQL = f"""
SELECT mapname,
       COUNT(DISTINCT (platform, matchid, dateid, roundnumber)) AS rounds,
       COUNT(*)                         AS player_rounds,
       SUM(isdead)                      AS deaths,
       100.0 * AVG(isdead)              AS death_rate,
       AVG(nbkills)                     AS kills_per_player_round
FROM {c.SRC}
GROUP BY mapname
ORDER BY death_rate DESC;
"""

KD_SQL = f"""
SELECT 'All players' AS grp, SUM(nbkills) AS kills, SUM(isdead) AS deaths,
       SUM(nbkills) / SUM(isdead) AS kd
FROM {c.SRC}
UNION ALL
SELECT role, SUM(nbkills), SUM(isdead), SUM(nbkills) / SUM(isdead)
FROM {c.SRC}
GROUP BY role
ORDER BY grp;
"""

ROLE_COLORS = {"Attacker": c.SERIES[0], "Defender": c.SERIES[1], "Reserve (both sides)": "#9c9c9c"}


def op_group(operator, role):
    return "Reserve (both sides)" if operator.endswith("RESERVE") else role


def pretty_op(name):
    unit, _, op = name.partition("-")
    if op == "RESERVE":
        return f"Reserve ({unit})"
    return "IQ" if op == "IQ" else op.title()


def main():
    c.setup_dirs()
    ops = c.query(OPERATORS_SQL)
    maps = c.query(MAPS_SQL)
    kd = c.query(KD_SQL)
    kd.to_csv(c.OUT_DIR / "extra_kd_summary.csv", index=False)
    print(kd.round(3).to_string(index=False))
    print()
    avg_kd = float(kd.loc[kd["grp"] == "All players", "kd"].iloc[0])
    ops.to_csv(c.OUT_DIR / "extra_operators.csv", index=False)
    maps.to_csv(c.OUT_DIR / "extra_maps.csv", index=False)
    print(ops.round(3).to_string(index=False))
    print()
    print(maps.round(3).to_string(index=False))

    # Operators: kills per round, colored by role
    d = ops.sort_values("kills_per_round")
    fig, ax = c.new_chart("Kills per round by operator",
                          "Average kills each time an operator is picked for a round.",
                          size=(9, 10))
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=c.GRID, linewidth=1)
    ax.spines["bottom"].set_visible(False)
    ax.barh([pretty_op(o) for o in d["operator"]], d["kills_per_round"],
            color=[ROLE_COLORS[op_group(o, r)] for o, r in zip(d["operator"], d["role"])],
            height=0.7, zorder=3)
    for i, v in enumerate(d["kills_per_round"]):
        ax.text(v + 0.01, i, f"{v:.2f}", va="center", fontsize=8, color=c.TEXT)
    ax.tick_params(axis="y", labelsize=8, labelcolor=c.TEXT_2)
    ax.set_xlabel("Kills per round", color=c.TEXT_2)
    ax.set_xlim(0, d["kills_per_round"].max() * 1.12)
    ax.margins(y=0.01)
    ax.legend(handles=[mpatches.Patch(color=col, label=role) for role, col in ROLE_COLORS.items()],
              frameon=False, loc="lower right", labelcolor=c.TEXT)
    c.save(fig, "extra_operator_kills.png")

    # Operators: K/D ratio, with the average K/D marked
    d = ops.sort_values("kd")
    fig, ax = c.new_chart("Kill/death ratio by operator",
                          f"Total kills / total deaths per operator. Dashed line: average K/D across "
                          f"all players ({avg_kd:.3f}).",
                          size=(9, 10))
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=c.GRID, linewidth=1)
    ax.spines["bottom"].set_visible(False)
    ax.barh([pretty_op(o) for o in d["operator"]], d["kd"],
            color=[ROLE_COLORS[op_group(o, r)] for o, r in zip(d["operator"], d["role"])],
            height=0.7, zorder=3)
    for i, v in enumerate(d["kd"]):
        ax.text(v + 0.01, i, f"{v:.2f}", va="center", fontsize=8, color=c.TEXT, zorder=5,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
    ax.axvline(avg_kd, color=c.TEXT_2, linewidth=1, linestyle="--", zorder=4)
    ax.annotate(f"Average {avg_kd:.3f}", (avg_kd, len(d) - 0.5), textcoords="offset points",
                xytext=(4, 0), fontsize=8, color=c.TEXT_2, va="bottom")
    ax.tick_params(axis="y", labelsize=8, labelcolor=c.TEXT_2)
    ax.set_xlabel("Kills per death", color=c.TEXT_2)
    ax.set_xlim(0, d["kd"].max() * 1.12)
    ax.margins(y=0.01)
    ax.legend(handles=[mpatches.Patch(color=col, label=role) for role, col in ROLE_COLORS.items()],
              frameon=False, loc="lower right", labelcolor=c.TEXT)
    c.save(fig, "extra_operator_kd.png")

    # Maps: death rate. The range is narrow (about 70-72%), so a dot plot on a zoomed axis;
    # bars would have to start at zero and would all look the same.
    m = maps.sort_values("death_rate").reset_index(drop=True)
    fig, ax = c.new_chart("Deaths by map: nearly identical",
                          "Share of player-rounds that end in the player's death. Note the narrow "
                          "axis: all maps are within 1.3 points.",
                          size=(9, 6.5))
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=c.GRID, linewidth=1)
    ax.spines["bottom"].set_visible(False)
    names = [n.replace("_", " ").title() for n in m["mapname"]]
    ax.hlines(range(len(m)), m["death_rate"].min() - 0.3, m["death_rate"], color=c.GRID,
              linewidth=1, zorder=2)
    ax.plot(m["death_rate"], range(len(m)), "o", color=c.SERIES[0], markersize=8,
            markeredgecolor="white", markeredgewidth=2, zorder=3)
    for i, v in enumerate(m["death_rate"]):
        ax.text(v + 0.05, i, f"{v:.1f}%", va="center", fontsize=8, color=c.TEXT)
    ax.set_yticks(range(len(m)))
    ax.set_yticklabels(names, fontsize=9, color=c.TEXT_2)
    ax.set_xlabel("Player-rounds ending in death", color=c.TEXT_2)
    ax.set_xlim(m["death_rate"].min() - 0.3, m["death_rate"].max() + 0.4)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.1f}%")
    c.save(fig, "extra_map_deaths.png")
    print(f"\nCharts saved to {c.FIG_DIR}")


if __name__ == "__main__":
    main()
