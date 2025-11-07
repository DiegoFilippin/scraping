import pandas as pd
from datetime import date, timedelta

# --- Configuration ---
CSV_FILE_NAME = 'obituario.csv'
DATE_COLUMN_NAME = 'Falecimento'
EXPECTED_DATE_FORMAT = '%d/%m/%Y'
NUMBER_OF_DAYS = 30
OUTPUT_EXCEL_FILE = 'obituario_last_30_days.xlsx'
# ---------------------

try:
    # 1. Calculate the date range
    today = date.today()
    start_date = today - timedelta(days=NUMBER_OF_DAYS)

    print(f"Filtering records from {start_date} to {today}...")
    print(f"Reading file: {CSV_FILE_NAME}...")

    # 2. Read the CSV file
    df = pd.read_csv(CSV_FILE_NAME)
    print(f"Successfully read {len(df)} total rows.")
    
    # --- Keep track of original columns ---
    original_columns = df.columns.tolist()
    print(f"Original columns: {original_columns}")

    # 3. Ensure the date column is in the correct format
    parsed_dates = pd.to_datetime(df[DATE_COLUMN_NAME], 
                                  format=EXPECTED_DATE_FORMAT, 
                                  errors='coerce')

    # 4. *** DIAGNOSTIC STEP ***
    invalid_date_count = parsed_dates.isna().sum()
    if invalid_date_count > 0:
        print(f"\nWARNING: Found {invalid_date_count} rows where the date in '{DATE_COLUMN_NAME}'")
        print("         was not in the format 'DD/MM/YYYY' and could not be processed.")
    else:
        print(f"Successfully parsed all dates in column '{DATE_COLUMN_NAME}'.")


    # 5. Add this new, correctly-parsed date column to our DataFrame
    df['parsed_date_for_filtering'] = parsed_dates.dt.date

    # 6. Filter the DataFrame
    filtered_df = df[
        (df['parsed_date_for_filtering'] >= start_date) &
        (df['parsed_date_for_filtering'] <= today)
    ]
    
    print(f"\nSuccessfully filtered {len(filtered_df)} records.")
    
    # 7. *** NEW STEP: Prepare final DataFrame ***
    #    Select only the *original* columns to exclude 'parsed_date_for_filtering'
    final_df = filtered_df[original_columns]

    # 8. Save the final DataFrame to an Excel file
    #    `index=False` prevents pandas from writing the DataFrame index as a column
    final_df.to_excel(OUTPUT_EXCEL_FILE, index=False)

    print(f"Results saved to: {OUTPUT_EXCEL_FILE} (without the temporary date column)")

except FileNotFoundError:
    print(f"Error: The file '{CSV_FILE_NAME}' was not found.")
except KeyError:
    print(f"Error: The column '{DATE_COLUMN_NAME}' was not found in the file '{CSV_FILE_NAME}'.")
except Exception as e:
    print(f"An error occurred: {e}")