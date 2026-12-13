-- Step 02: keep only Bomb matches, and drop any match with a round over 282s.
-- Match key: (platform, matchid, dateid). One duration per round = MEDIAN across players,
-- so a single player's bad value doesn't drop a match. 282s is where round counts drop off
-- (timeout rounds end at ~230s, plus up to 52.5s for a planted defuser).
-- Run from the R6_Data_Analysis folder (or with run_pipeline.py).
COPY (
    WITH bomb AS (
        SELECT *
        FROM read_parquet('data/dropped_attachments.parquet')
        WHERE gamemode = 'BOMB'
    ),
    long_matches AS (
        SELECT DISTINCT platform, matchid, dateid
        FROM (
            SELECT platform, matchid, dateid, roundnumber,
                   MEDIAN(roundduration) AS duration
            FROM bomb
            GROUP BY platform, matchid, dateid, roundnumber
        )
        WHERE duration > 282
    )
    SELECT b.*
    FROM bomb b
    ANTI JOIN long_matches l
        USING (platform, matchid, dateid)
) TO 'data/bomb_no_long_rounds.parquet' (FORMAT PARQUET);
