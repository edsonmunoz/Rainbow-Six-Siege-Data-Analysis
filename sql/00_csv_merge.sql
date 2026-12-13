-- Step 00: merge the raw Kaggle CSVs (22 files) into one parquet file.
-- Put the CSVs in data/raw/ (or make data/raw a link to the folder that holds them).
-- Run from the R6_Data_Analysis folder (or with run_pipeline.py).
COPY (
    SELECT * FROM read_csv_auto('data/raw/*.csv')
) TO 'data/combined.parquet' (FORMAT PARQUET);
