-- Step 01: drop weapon attachment columns (not used by any hypothesis).
-- Keeps primaryweapon / secondaryweapon for weapon and operator stats.
-- Run from the R6_Data_Analysis folder (or with run_pipeline.py).
COPY (
    SELECT * EXCLUDE (
        primarysight, primarygrip, primaryunderbarrel, primarybarrel,
        secondarysight, secondarygrip, secondaryunderbarrel, secondarybarrel
    )
    FROM read_parquet('data/combined.parquet')
) TO 'data/dropped_attachments.parquet' (FORMAT PARQUET);
