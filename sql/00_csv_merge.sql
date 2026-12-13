COPY (
        SELECT * FROM read_csv_auto('r6_data/*.csv')
    ) TO 'R6_Data_Analysis/data/combined.parquet' (FORMAT PARQUET);