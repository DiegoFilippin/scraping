import pandas as pd
from pathlib import Path

# --- 1. Configuration ---
# Set the path to your main parent folder
parent_folder_path = Path('/home/paya/Desktop/DEV SYNSOFT/Ready for everyday development')

# Set the name for your final combined AND cleaned file
output_file_name = 'combined_and_cleaned.csv'

# --- 2. Define Column Groups ---
# List of columns to merge for each category
column_groups = {
    'Name': [
        'FALECIDO', 'name', 'Nome', 'Name', 'falecido', 'nome', 
        'OS_FALECIDO'
    ],
    'Nickname': [
        'APELIDO'
    ],
    'Date_of_Death': [
        'data_do_falecimento', 'Data do Falecimento', 'date_of_death', 
        'data_de_falecimento', 'Date of Death', 'date of death', 
        'OS_DTFALEC', 'DATA', 'Date', 'date', 
        'data', 'Falecimento'
    ],
    'Age': [
        'IDADE', 'idade', 'Idade', 'age', 'Age', 'OS_IDADE'
    ],
    'Date_of_Birth': [
        'date_of_birth', 'date of birth', 'Date of Birth'
    ],
    'Filiation': [
        'Filiacao', 'Filiação', 'filiacao'
    ],
    'Name_of_Father': [
        'Nome do Pai', 'nome_pai'
    ],
    'Name_of_Mother': [
        'Nome da Mãe', 'nome_mae'
    ],
    'Spouse': [
        'Conjuge', 'conjuge'
    ],
    'Location': [
        'Local do Falecimento', 'place_of_death', 'City', 
        'LOCSEP_DESCRICAO', 'LOCVEL_DESCRICAO', 'LOCALCORPO_DESC'
    ],
    'Burial_DT': [
        'OS_DTSEPULTA', 'OS_HORASEPULTA', 'OS_HORAOBITO'
    ],
    'Date_Added': [
        'ADICIONADO', 'ADICIONADO_DT'
    ]
}

# --- 3. Read and Combine All CSVs ---

print("Finding CSV files...")
csv_files = list(parent_folder_path.rglob('*.csv'))

if not csv_files:
    print(f"No CSV files were found in '{parent_folder_path}'.")
else:
    print(f"Found {len(csv_files)} CSV files. Reading and combining...")
    
    all_dataframes = []
    for file in csv_files:
        try:
            # Read all data as 'str' to avoid type conflicts
            df = pd.read_csv(file, dtype=str)
            all_dataframes.append(df)
        except Exception as e:
            print(f"Error reading {file}: {e}")
            
    if not all_dataframes:
        print("No CSV files were successfully read.")
    else:
        # Combine all dataframes, keeping all columns
        combined_df = pd.concat(all_dataframes, join='outer', ignore_index=True)
        print("All files combined. Starting normalization...")

        # --- 4. Normalize and Coalesce Columns ---
        
        # Create a new, clean dataframe to store results
        cleaned_df = pd.DataFrame()
        
        # Keep track of columns we've already processed
        processed_cols = set()

        for new_col, old_cols in column_groups.items():
            # Find which of the old_cols actually exist in our combined_df
            existing_cols = [col for col in old_cols if col in combined_df.columns]
            
            if existing_cols:
                # Get the data from these columns
                subset_df = combined_df[existing_cols]
                
                # 'bfill' (back-fill) along the column axis (axis=1)
                # This fills NaN values with the next valid value in the row
                # .iloc[:, 0] then selects the first column, which now has the
                # first available non-null value from the group.
                cleaned_df[new_col] = subset_df.bfill(axis=1).iloc[:, 0]
                
                # Add these columns to our processed set
                processed_cols.update(existing_cols)
            else:
                print(f"  - No columns found for group: {new_col}")

        # --- 5. Keep All Remaining Unique Columns ---
        
        # Find all columns that were NOT part of any group
        all_original_cols = set(combined_df.columns)
        remaining_cols = list(all_original_cols - processed_cols)
        
        # Add these remaining columns to our clean dataframe
        cleaned_df[remaining_cols] = combined_df[remaining_cols]
        
        # --- 6. Save the Final Clean File ---
        
        output_path = parent_folder_path / output_file_name
        
        # Save the new clean DataFrame to a single CSV
        cleaned_df.to_csv(output_path, index=False)
        
        print("\n--- Success! ---")
        print(f"Cleaned and combined file saved to: '{output_path}'")