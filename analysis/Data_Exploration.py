import duckdb
from pathlib import Path
from time import perf_counter

#group by match ids and make some connections about the matches
#make some general connections about operators and weapons used on a map and why
#maybe gadgets
#consider rank

# Resolve the dataset relative to this file so the script works from any directory
DATA = (Path(__file__).resolve().parent.parent / "data" / "bomb_no_long_rounds.parquet").as_posix()
SRC = f"read_parquet('{DATA}')"

con = duckdb.connect()


def print_rows(rows):
    for row in rows:
        print(row)
    print("\n")


def main():
    start = perf_counter()

    #save col names and types
    schema = con.execute(f"SELECT column_name, column_type FROM (DESCRIBE SELECT * FROM {SRC})").fetchall()
    varChar_cols = [name for name, ctype in schema if ctype == "VARCHAR"]
    nonVarChar_cols = [name for name, ctype in schema if ctype != "VARCHAR"]
    print("Column Names:\n")
    print(varChar_cols)
    print(nonVarChar_cols)

    #search for NULL values based on col types
    print("\nLook for NULL values: \n")
    null_value = 0
    for col in varChar_cols:
        null_search_query = f"""
        SELECT COUNT(*) AS null_like_vals
        FROM {SRC}
        WHERE "{col}" IS NULL OR TRIM(LOWER("{col}")) IN ('null', 'none', 'na', '');
        """
        count = con.execute(null_search_query).fetchone()[0]
        if count > 0:
            print("varChars")
            print(f"{col}: {count}")
            null_value = 1

    for col in nonVarChar_cols:
        null_search_query = f"""
        SELECT COUNT(*) AS null_rows
        FROM {SRC}
        WHERE "{col}" IS NULL;
        """
        count = con.execute(null_search_query).fetchone()[0]
        if count > 0:
            print("nonVarChars")
            print(f"{col}: {count}")
            null_value = 1
    if not null_value:
        print("No NULL values found")

    #check categorical column names for consistency
    print("\nCategorical variable Counts:\n")
    categorical_cols = ["platform", "gamemode", "mapname", "objectivelocation", "winrole", "endroundreason", "skillrank", "role", "team", "haswon", "operator", "isdead", "primaryweapon", "primaryweapontype", "secondaryweapon", "secondaryweapontype", "secondarygadget"]
    for col in categorical_cols:
        col_check_query = f"""
        SELECT "{col}" AS value, COUNT(*) AS count
        FROM {SRC}
        GROUP BY "{col}"
        ORDER BY count ASC;
        """
        print(col)
        print(con.execute(col_check_query).fetchall())

    #check numerical variable consistency
    print("\nNumerical variable anomaly counts: \n")
    numerical_cols = ["dateid", "matchid", "roundnumber", "roundduration", "clearancelevel", "nbkills"]
    for col in numerical_cols:
        col_check_query = f"""
        SELECT COUNT(*) AS negative_vals
        FROM {SRC}
        WHERE "{col}" < 0;
        """
        print(f"{col}: {con.execute(col_check_query).fetchone()[0]}")

    #check player count per round consistency
    print("\nCheck rounds without full players:\n")
    playercount_query = f"""
        SELECT COUNT(*)
        FROM (
            SELECT platform, matchid, dateid, roundnumber, COUNT(*) AS players
            FROM {SRC}
            GROUP BY platform, matchid, dateid, roundnumber
            HAVING players != 10
        )
        """
    print(str(con.execute(playercount_query).fetchone()[0]) + "\n")

    #player count distribution
    print("\nPlayerDistribution\n")
    playerdistributionperround_query = f"""
        SELECT player_count, COUNT(*) AS num_rounds
        FROM (
            SELECT platform, matchid, dateid, roundnumber, COUNT(*) AS player_count
            FROM {SRC}
            GROUP BY platform, matchid, dateid, roundnumber
        )
        GROUP BY player_count
        ORDER BY player_count;
        """
    print(con.execute(playerdistributionperround_query).fetchall())

    #check for exact duplicates (slow on the full dataset)
    #print("\nDuplicate Rows\n")
    #exactduplicates_query = f"""
    #    SELECT COUNT(*) AS total_rows, COUNT(DISTINCT *) AS unique_rows, COUNT(*) - COUNT(DISTINCT *) AS duplicate_rows
    #    FROM {SRC};
    #    """
    #print(con.execute(exactduplicates_query).fetchone())

    #check pc/console stats differences
    print("Avg Kills and Round Duration by console")
    query = f"""
        SELECT platform,
        COUNT(*) AS rows,
        AVG(nbkills) AS avg_kills,
        AVG(roundduration) AS avg_duration
        FROM {SRC}
        GROUP BY platform;
    """
    print_rows(con.execute(query).fetchall())

    #check for Bomb rounds over 282s (225s ranked timer + 52.5s defuser = 277.5s; the data shows the real limit is ~282s)
    #one duration per round = MEDIAN across players, so a single player's bad value doesn't flag the round
    #step 02 already drops these matches, so on the cleaned file this should print nothing
    print("Match_id with bad Bomb rounds counts")
    query = f"""
        SELECT platform, matchid, dateid, COUNT(*) AS bad_rounds
        FROM (
            SELECT platform, matchid, dateid, roundnumber,
                   MEDIAN(roundduration) AS duration
            FROM {SRC}
            WHERE gamemode = 'BOMB'
            GROUP BY platform, matchid, dateid, roundnumber
        )
        WHERE duration > 282
        GROUP BY platform, matchid, dateid
        ORDER BY bad_rounds DESC
        LIMIT 20;
    """
    match_ids_w_bad_rounds = con.execute(query).fetchall()
    print_rows(match_ids_w_bad_rounds)

    #check anomaly rounds for the worst match found above
    if match_ids_w_bad_rounds:
        worst_platform, worst_match, worst_date = match_ids_w_bad_rounds[0][:3]
        print(f"{worst_platform} match_id {worst_match} on {worst_date} rounds with time")
        query = f"""
            SELECT DISTINCT roundnumber, roundduration
            FROM {SRC}
            WHERE platform = ? AND matchid = ? AND dateid = ?
            ORDER BY roundnumber;
        """
        print_rows(con.execute(query, [worst_platform, worst_match, worst_date]).fetchall())

    #check player-round consistency
    print("amount of rows per round")
    query = f"""
        SELECT platform, matchid, dateid, roundnumber, COUNT(*) AS rows_per_round
        FROM {SRC}
        GROUP BY platform, matchid, dateid, roundnumber
        ORDER BY rows_per_round DESC
        LIMIT 20;
    """
    print_rows(con.execute(query).fetchall())

    #check operator appearance per round
    #reserves (GIGN, GSG9, SAS, SPETSNAZ, SWAT) can legitimately appear up to 5 times on one team
    print("Operator appearance per round")
    query = f"""
        SELECT platform, matchid, dateid, roundnumber, team, operator, COUNT(*) AS rows_per_key
        FROM {SRC}
        GROUP BY platform, matchid, dateid, roundnumber, team, operator
        ORDER BY rows_per_key DESC
        LIMIT 20;
    """
    print_rows(con.execute(query).fetchall())

    #check unique operators per team per round (should be 5 or less)
    #values of 10+ came from reused match IDs; fixed by the (platform, matchid, dateid) key
    print("unique operators per team per round")
    query = f"""
        SELECT platform, matchid, dateid, roundnumber, team,
        COUNT(DISTINCT operator) AS distinct_ops
        FROM {SRC}
        GROUP BY platform, matchid, dateid, roundnumber, team
        ORDER BY distinct_ops DESC
        LIMIT 20;
    """
    print_rows(con.execute(query).fetchall())

    #unique operators per team for a specific match-round
    #matchid 244781541 is reused for two PS4 matches; dateid separates them
    print("unique operators for a specific round")
    query = f"""
        SELECT DISTINCT platform, dateid, team, operator
        FROM {SRC}
        WHERE matchid = 244781541
        AND roundnumber = 9
        ORDER BY platform, dateid, team, operator;
    """
    print_rows(con.execute(query).fetchall())

    print("Runtime: " + str(perf_counter() - start))


if __name__ == "__main__":
    main()
