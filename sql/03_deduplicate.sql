-- Step 03: remove duplicate rows.
-- (a) Exact duplicate rows (1,534) are removed with DISTINCT. Rows that share a round,
--     operator and loadout but differ elsewhere (kills, deaths, level) are kept: they are
--     different players who picked the same reserve operator with the same loadout.
-- (b) A regular (non-reserve) operator can only be picked by one player per team per round.
--     8 such pairs remain after (a): same player logged twice with a different loadout and an
--     impossible round duration. Keep one row per pair (first by weapon/gadget name, so the
--     choice is repeatable) to preserve the team's player count.
-- Run from the repo root, like the earlier steps.
COPY (
    SELECT *
    FROM (SELECT DISTINCT * FROM read_parquet('R6_Data_Analysis/data/bomb_no_long_rounds.parquet'))
    QUALIFY operator LIKE '%RESERVE'
         OR ROW_NUMBER() OVER (
                PARTITION BY platform, matchid, dateid, roundnumber, team, operator
                ORDER BY primaryweapon, secondaryweapon, secondarygadget
            ) = 1
) TO 'R6_Data_Analysis/data/deduplicated.parquet' (FORMAT PARQUET);
