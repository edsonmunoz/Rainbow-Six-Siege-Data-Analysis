-- Step 01: drop weapon attachment columns (not used by any hypothesis).
-- Keeps primaryweapon / secondaryweapon for weapon and operator stats.
-- Run from the repo root, like 00_csv_merge.sql.
COPY (
    SELECT * EXCLUDE (
        primarysight, primarygrip, primaryunderbarrel, primarybarrel,
        secondarysight, secondarygrip, secondaryunderbarrel, secondarybarrel
    )
    FROM read_parquet('R6_Data_Analysis/data/combined.parquet')
) TO 'R6_Data_Analysis/data/dropped_attachments.parquet' (FORMAT PARQUET);
