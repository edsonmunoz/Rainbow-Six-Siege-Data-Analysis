-- Step 02: keep only Bomb matches, and drop any match with a round over 282s.
-- Match key: (platform, matchid, dateid). One duration per round = MEDIAN across players,
-- so a single player's bad value doesn't drop a match. 282s is where round counts drop off
-- (225s ranked timer + 52.5s defuser = 277.5s, plus a few seconds of slack seen in the data).
-- Run from the repo root, like the earlier steps.
COPY (
    WITH bomb AS (
        SELECT *
        FROM read_parquet('R6_Data_Analysis/data/dropped_attachments.parquet')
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
) TO 'R6_Data_Analysis/data/bomb_no_long_rounds.parquet' (FORMAT PARQUET);
