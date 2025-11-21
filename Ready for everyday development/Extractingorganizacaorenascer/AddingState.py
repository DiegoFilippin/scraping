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

    # Add the new column 'UF' and set its value to 'SC' for all rows
    df['UF'] = 'MG'

    print(f"Added 'UF' column with value {df['UF'][0]} for all rows.")

    # Save the modified DataFrame to a new CSV file
    # index=False prevents pandas from writing the row index as a column
    df.to_csv(output_file, index=False)

    print(f"Successfully saved the modified data to '{output_file}'.")

except FileNotFoundError:
    print(f"Error: The file '{input_file}' was not found.")
    print("Please make sure the file is in the same directory as the script.")
except Exception as e:
    print(f"An unexpected error occurred: {e}")