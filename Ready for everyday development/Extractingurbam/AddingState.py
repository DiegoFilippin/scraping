import pandas as pd

# Define the input and output filenames
input_file = 'obituaries.csv'
output_file = 'obituaries.csv'

try:
    # Read the original CSV file into a pandas DataFrame
    # We specify dtype=str to treat all columns as text initially,
    # which is safer for CSV manipulation.
    df = pd.read_csv(input_file, dtype=str, keep_default_na=False)

    print(f"Successfully read '{input_file}'.")
    print(f"Original columns: {list(df.columns)}")
    print(f"Total rows: {len(df)}")

    # --- New Logic Block ---

    # Check if the 'UF' column already exists
    if 'UF' in df.columns:
        print("Found 'UF' column. Filling only empty/null values...")

        # Create a mask to find rows where 'UF' is NaN, None, '', or just whitespace
        # .isna() catches NaN/None
        # .str.strip() == '' catches empty strings ('') and whitespace strings (' ')
        is_null_mask = (df['UF'].isna()) | (df['UF'].str.strip() == '')

        # Get a count of rows that will be changed
        rows_to_update = is_null_mask.sum()

        # Use .loc to set the value only for rows in the mask
        df.loc[is_null_mask, 'UF'] = 'SP'

        print(f"Updated {rows_to_update} rows where 'UF' was empty.")

    else:
        # If the column doesn't exist, create it and set 'SP' for all rows
        print("No 'UF' column found. Creating new column...")
        df['UF'] = 'SP'
        print(f"Added 'UF' column and set all {len(df)} rows to 'SP'.")

    # --- End of New Logic Block ---

    # Save the modified DataFrame to the same CSV file
    # index=False prevents pandas from writing the row index as a column
    df.to_csv(output_file, index=False)

    print(f"Successfully saved the modified data to '{output_file}'.")

except FileNotFoundError:
    print(f"Error: The file '{input_file}' was not found.")
    print("Please make sure the file is in the same directory as the script.")
except Exception as e:
    print(f"An unexpected error occurred: {e}")