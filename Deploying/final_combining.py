import pandas as pd
import time
import sys
import numpy as np # <-- CHANGED: Added numpy for np.nan

# --- Configuration ---
INPUT_CSV_FILE = '/Users/felipequadros/DEV-SYNSOFT/No git/combined_all.csv' # CHANGE THIS to your file name
OUTPUT_CSV_FILE = 'cleaned_obituaries.csv'

# This is the mapping from the previous step
SCHEMA_MAP = {
    # Deceased Person's Info
    'deceased_name': ['Name', 'name', 'nome', 'Nome', 'OS_FALECIDO', 'FALECIDO', 'falecido', 'OS_FALECIDO '],
    'date_of_death': ['Date_of_Death', 'death_date', 'data_falecimento', 'Data do Falecimento', 'OS_DTFALEC', 'Date of Death', 'date_of_death', 'Falecimento', 'date of death', 'Data e hora do Falecimento', 'data_de_falecimento', 'data_do_falecimento'],
    'time_of_death': ['Time_of_Death', 'death_time', 'OS_HORAOBITO', 'Data e hora do Falecimento'],
    'date_of_birth': ['Date_of_Birth', 'birth_date', 'Date of Birth', 'date_of_birth', 'date of birth'],
    'age': ['Age', 'age', 'idade', 'Idade', 'OS_IDADE', 'IDADE'],
    'gender': ['gender', 'Gender'],
    'profession': ['Profession', 'Profissão'],
    'place_of_death': ['Local do Falecimento', 'place_of_death'],
    
    # Location Info
    'city': ['city', 'cidade', 'City', 'burial city', 'funeral city', 'local'],
    'state_uf': ['UF', 'burial state', 'funeral state'], # <-- This list is now just for reference, the logic is custom
    
    # Family Contacts (for the CRM)
    'contact_spouse': ['Spouse', 'Cônjuge', 'Conjuge', 'conjuge', 'marital_status_info'],
    'contact_parents': ['Pais', 'Filiacao', 'Filiação', 'filiacao'],
    'contact_father': ['Nome do Pai', 'nome_pai'],
    'contact_mother': ['Nome da Mãe', 'nome_mae'],
    'contact_children': ['Children', 'Filhos', 'Filhos(as)', 'filhos'],
    'contact_inlaws': ['Genros_Noras', 'Genros', 'Noras'],
    'contact_grandchildren': ['Grandchildren', 'Netos', 'Netos(as)'],
    'contact_great_grandchildren': ['Great_Grandchildren', 'Bisnetos', 'Bisnetos(as)'],
    'contact_siblings': ['Irmãos'],
    'contact_other_family': ['Outros_Familiares'],
    'contact_generic_family': ['deixa'],
    
    # Other Details
    'burial_details': ['data_cerimonia', 'data_sepultamento', 'OS_DTSEPULTA', 'OS_HORASEPULTA', 'LOCSEP_DESCRICAO', 'LOCVEL_DESCRICAO', 'LOCALCORPO_DESC', 'burial end date', 'burial location', 'burial start date', 'cortege start date', 'cremation', 'funeral end date', 'funeral location', 'funeral start date'],
    'other_info': ['Other_Info', 'Other_Details', 'OS_HISTORICO', 'Causa Mortis', 'Outras Informações'],
    'source_link': ['Link', 'link', 'source_url', 'Available_URL'],
    
    # <-- 'scrape_date' is removed. It's now used as a fallback for 'date_of_death'.
}
# --- End of Configuration ---


def clean_dataframe(df):
    """
    Consolidates a DataFrame based on the SCHEMA_MAP.
    It picks the first non-null value from the list of mapped columns.
    """
    print("Creating new clean DataFrame...")
    # Create a new, empty DataFrame with our clean column names
    clean_df = pd.DataFrame(columns=SCHEMA_MAP.keys())
    
    # Get a list of columns that *actually exist* in the loaded CSV
    existing_columns = set(df.columns)
    
    for target_col, source_cols in SCHEMA_MAP.items():
        # Find which of the source_cols for this target_col actually exist
        cols_to_use = [col for col in source_cols if col in existing_columns]
        
        if not cols_to_use:
            print(f"  > Warning: No source columns found for '{target_col}'. It will be empty.")
            continue
        
        # --- START: SPECIAL HANDLING FOR state_uf --- # <-- CHANGED SECTION
        if target_col == 'state_uf':
            print("Applying custom priority logic for 'state_uf'...")
            
            # 1. Define your desired priority order
            priority_list = ['burial state', 'funeral state', 'UF']
            
            # 2. Find which of these exist, IN PRIORITY ORDER
            priority_cols_to_use = [col for col in priority_list if col in existing_columns]

            if not priority_cols_to_use:
                 print(f"  > Warning: No source columns found for '{target_col}'. It will be empty.")
                 continue # Skip to the next target_col
            
            # 3. Create a temporary DataFrame, replacing empty/space strings with NaN
            temp_df = df[priority_cols_to_use].copy()
            for col in priority_cols_to_use:
                # This regex replaces empty strings ('') or whitespace-only strings (' ') with NaN
                temp_df[col] = temp_df[col].replace(r'^\s*$', np.nan, regex=True)

            # 4. Apply the bfill logic on the priority-ordered, cleaned columns
            # bfill(axis=1) fills NaN by looking at the column to its right.
            # .iloc[:, 0] takes the first column.
            # This makes the *first* column in our priority_cols_to_use list that
            # has a valid value (not NaN, '', or ' ') the winner.
            clean_df[target_col] = temp_df[priority_cols_to_use].bfill(axis=1).iloc[:, 0]
            print("  > 'state_uf' logic applied.")
        
        # --- END: SPECIAL HANDLING FOR state_uf ---
        
        else:
            # This is the original, generic consolidation magic:
            clean_df[target_col] = df[cols_to_use].bfill(axis=1).iloc[:, 0]

    # --- START: SPECIAL HANDLING FOR DATE_OF_DEATH --- #
    print("Applying fallback logic for 'date_of_death'...")
    
    # Define the fallback columns (what was 'scrape_date')
    fallback_date_cols = ['date', 'DATA', 'data', 'Date', 'ADICIONADO_DT']
    
    # Find which fallback columns exist in the original CSV
    fallback_cols_to_use = [col for col in fallback_date_cols if col in existing_columns]
    
    if fallback_cols_to_use:
        # Consolidate the fallback columns into a temporary Series
        fallback_dates = df[fallback_cols_to_use].bfill(axis=1).iloc[:, 0]
        
        # Use .fillna() to apply the fallback dates ONLY where 'date_of_death' is still NaN
        clean_df['date_of_death'] = clean_df['date_of_death'].fillna(fallback_dates)
        print("  > Fallback logic applied.")
    else:
        print("  > Warning: No fallback date columns found. Skipping fallback.")
    # --- END OF SPECIAL HANDLING ---
            
    return clean_df


# --- Main Script (No changes below this line) ---
start_time = time.time()
print(f"Loading '{INPUT_CSV_FILE}'...")

try:
    # Use 'low_memory=False' to help with large files and mixed types
    df = pd.read_csv(INPUT_CSV_FILE, low_memory=False)
except FileNotFoundError:
    print(f"ERROR: File not found: '{INPUT_CSV_FILE}'. Please check the file name.")
    sys.exit()
except Exception as e:
    print(f"An error occurred while loading the CSV: {e}")
    sys.exit()

print(f"Loaded {len(df)} rows and {len(df.columns)} columns.")
print("---")

# Step 1: Remove EXACT duplicate rows
print("Step 1: Removing exact duplicate rows...")
initial_rows = len(df)
df.drop_duplicates(inplace=True)
rows_removed = initial_rows - len(df)
print(f"Removed {rows_removed} exact duplicate rows. {len(df)} rows remaining.")
print("---")

# Step 2: Consolidate messy columns into the clean schema
print("Step 2: Consolidating columns based on schema map...")
df_clean = clean_dataframe(df)
print("Column consolidation complete.")
print("---")

# Step 3: (Recommended) Remove *logical* duplicates
print("Step 3: Removing logical duplicates (based on name and date of death)...")
key_cols = ['deceased_name', 'date_of_death']
initial_rows = len(df_clean)

# Drop rows where BOTH name and date_of_death are missing
df_clean.dropna(subset=key_cols, how='all', inplace=True)
rows_removed = initial_rows - len(df_clean)
if rows_removed > 0:
    print(f"Removed {rows_removed} rows with no name or date of death.")

# Drop rows that are duplicates based on our key columns
initial_rows = len(df_clean)
df_clean.drop_duplicates(subset=key_cols, keep='first', inplace=True)
rows_removed = initial_rows - len(df_clean)
print(f"Removed {rows_removed} logical duplicate rows. {len(df)} rows remaining.")
print("---")

# Step 4: Save the final clean file
print(f"Step 4: Saving clean data to '{OUTPUT_CSV_FILE}'...")
df_clean.to_csv(OUTPUT_CSV_FILE, index=False, encoding='utf-8-sig')

end_time = time.time()
print("\n--- DONE! ---")
print(f"Successfully cleaned and saved {len(df_clean)} rows.")
print(f"Total time taken: {end_time - start_time:.2f} seconds.")