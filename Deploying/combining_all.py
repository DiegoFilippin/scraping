import pandas as pd
from pathlib import Path

# --- Configuration ---
# 1. Set the path to your main parent folder
parent_folder_path = Path('/Users/felipequadros/DEV-SYNSOFT/Ready for everyday development')

# 2. Set the name for your final combined file
output_file_name = '/Users/felipequadros/DEV-SYNSOFT/No git/combined_all.csv'
# ---------------------

# Find all CSV files recursively in the parent folder
# .rglob('*.csv') means "recursive glob" (search) for any file ending in .csv
csv_files = list(parent_folder_path.rglob('*.csv'))

if not csv_files:
    print(f"No CSV files were found in '{parent_folder_path}'.")
else:
    print(f"Found {len(csv_files)} CSV files. Processing...")
    
    # Create a list to hold all the individual DataFrames
    all_dataframes = []
    
    # Loop through the list of found CSV files
    for file in csv_files:
        try:
            # Read the CSV file into a DataFrame
            df = pd.read_csv(file)
            all_dataframes.append(df)
            print(f"  ... read {file.name}")
        except Exception as e:
            print(f"Error reading {file}: {e}")
            
    # Make sure we successfully read at least one file
    if all_dataframes:
        # This is the key step!
        # pd.concat combines the list of DataFrames.
        # join='outer' keeps all columns from all files.
        # ignore_index=True creates a new, clean index (0, 1, 2, ...)
        combined_df = pd.concat(all_dataframes, join='outer', ignore_index=True)
        
        # Define the full path for the output file
        output_path = parent_folder_path / output_file_name
        
        # Save the combined DataFrame to a new CSV file
        # index=False prevents pandas from writing an extra "Unnamed: 0" column
        combined_df.to_csv(output_path, index=False)
        
        print(f"\nSuccess! All files combined into: '{output_path}'")
    else:
        print("No CSV files were successfully read.")