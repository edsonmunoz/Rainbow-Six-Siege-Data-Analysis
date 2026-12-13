"""Shared settings for the hypothesis scripts: data path, match rank, chart styling.

Rules here follow the README (match key, match rank, round winner).
"""
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DATA = (ROOT / "data" / "deduplicated.parquet").as_posix()
SRC = f"read_parquet('{DATA}')"
FIG_DIR = ROOT / "analysis" / "figures"
OUT_DIR = ROOT / "analysis" / "output"

RANKS = ["Unranked", "Copper", "Bronze", "Silver", "Gold", "Platinum", "Diamond"]
MIN_MATCHES_TO_PLOT = 500  # Unranked (77 matches) is too small to plot

# Match rank = rounded average of player ranks (Copper = 1 .. Diamond = 6), Unranked left out.
MATCH_RANK_CTE = f"""
match_rank AS (
    SELECT platform, matchid, dateid,
           COALESCE(ROUND(AVG(CASE skillrank
               WHEN 'Copper' THEN 1 WHEN 'Bronze' THEN 2 WHEN 'Silver' THEN 3
               WHEN 'Gold' THEN 4 WHEN 'Platinum' THEN 5 WHEN 'Diamond' THEN 6 END)), 0)::INT AS rank_num
    FROM {SRC}
    GROUP BY platform, matchid, dateid
)"""

# Palette (reference data-viz palette): categorical slots, ink, diverging pair
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
DIVERGING = ["#1757ac", "#519ced", "#efefef", "#f07a7b", "#b52a2b"]  # blue <-> gray <-> red


def query(sql):
    return duckdb.connect().execute(sql).df()


def setup_dirs():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def add_rank_names(df):
    df["rank"] = [RANKS[r] for r in df["rank_num"]]
    return df


def new_chart(title, subtitle, size=(9, 5.5)):
    fig, ax = plt.subplots(figsize=size, dpi=150)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=TEXT_2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    fig.suptitle(title, x=0.06, ha="left", fontsize=13, color=TEXT, fontweight="bold")
    ax.set_title(subtitle, loc="left", fontsize=9, color=TEXT_2)
    return fig, ax


def rank_axis(ax, df, n_col, n_label):
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels([f"{r}\n{int(n):,}" for r, n in zip(df["rank"], df[n_col])],
                       fontsize=9, color=TEXT_2)
    ax.set_xlabel(n_label, fontsize=9, color=TEXT_2)


def line(ax, df, col, color, name=None, label_ends=True, fmt="{:.1f}%", below=False):
    x = range(len(df))
    ax.plot(x, df[col], color=color, linewidth=2, marker="o", markersize=8,
            markeredgecolor="white", markeredgewidth=2, label=name, zorder=3)
    if label_ends:
        dy, va = (-10, "top") if below else (10, "bottom")
        for i in (0, len(df) - 1):
            ax.annotate(fmt.format(df[col].iloc[i]), (i, df[col].iloc[i]),
                        textcoords="offset points", xytext=(0, dy), ha="center",
                        va=va, color=TEXT, fontsize=9)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, facecolor="white")
    plt.close(fig)
