"""Rebuild the cleaned data by running the SQL steps in sql/ in order.

Paths in the SQL files are relative to this folder, so the steps run with this folder as the
working directory, wherever the script is started from. Raw Kaggle CSVs go in data/raw/.

    python run_pipeline.py            # all steps
    python run_pipeline.py 02 03      # only the listed steps
"""
import os
import sys
from pathlib import Path
from time import perf_counter

import duckdb

ROOT = Path(__file__).resolve().parent


def main():
    os.chdir(ROOT)
    wanted = set(sys.argv[1:])
    steps = sorted((ROOT / "sql").glob("[0-9][0-9]_*.sql"))
    con = duckdb.connect()
    for step in steps:
        if wanted and step.name[:2] not in wanted:
            continue
        start = perf_counter()
        con.execute(step.read_text())
        print(f"{step.name}: done in {perf_counter() - start:.1f}s")


if __name__ == "__main__":
    main()
