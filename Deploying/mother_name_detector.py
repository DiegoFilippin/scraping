import pandas as pd
import re
import os

# --- CONFIGURATION ---
INPUT_FILE = '/Users/felipequadros/DEV-SYNSOFT/No git/cleaned_obituaries.csv'  # Your input file name
OUTPUT_FILE = '/Users/felipequadros/DEV-SYNSOFT/No git/cleaned_obituaries.csv'   # Output file name (overwrite)

# --- FUNCTIONS ---

def get_gender(full_name):
    """
    Detects if a name is likely female based on Portuguese naming conventions.
    Returns 'female', 'male', or 'unknown'.
    """
    if not isinstance(full_name, str) or not full_name.strip():
        return 'unknown'
    
    first_name = full_name.strip().split()[0].lower()
    
    # Common female names that do NOT end in 'a'
    female_exceptions = {
        'beatriz', 'raquel', 'alice', 'simone', 'solange', 'marlene', 'irene', 
        'salete', 'ivone', 'ione', 'ines', 'inez', 'lurdes', 'mercedes', 
        'dolores', 'clarice', 'berenice', 'eunice', 'janice', 'joyce', 'kelly', 
        'lili', 'nair', 'noemi', 'ruth', 'miriam', 'carmem', 'ester', 'rute', 
        'liz', 'isabel', 'mabel', 'maribel', 'roseli', 'rosely', 'sirlei', 'shirley',
        'edith', 'judith', 'elizabeth', 'margareth', 'elisabeth', 'suelen', 'ellen',
        'helen', 'jaqueline', 'katlen', 'ketlen', 'madaleine', 'madeleine', 'nilce',
        'nilza', 'terezinha', 'derceli', 'nilca', 'marlete', 'amenaide'
    }
    
    # Common male names that DO end in 'a'
    male_exceptions = {
        'djalma', 'ubirajara', 'luca', 'juca', 'boaventura', 'biratan', 'sasha'
    }
    
    if first_name in female_exceptions:
        return 'female'
    if first_name in male_exceptions:
        return 'male'
        
    if first_name.endswith('a'):
        return 'female'
    
    return 'male'

def extract_mother(parents_str):
    """
    Splits the parents string (by ';' or ' e ') and returns the first female name found.
    Handles "(in memoriam)" suffix and cleans up the name.
    """
    if not isinstance(parents_str, str) or not parents_str.strip():
        return None
    
    # Split by ';' or ' e ' to handle cases like "Father; Mother" or "Father e Mother"
    parts = re.split(r';|\s+e\s+', parents_str)
    
    for part in parts:
        # Remove "(in memoriam)" or "(in memorirm)" (typo variant) and clean up
        name = re.sub(r'\s*\(in memori[ar]m\)\s*', '', part, flags=re.IGNORECASE).strip()
        
        if not name:
            continue
            
        if get_gender(name) == 'female':
            return name # Return the first mother found
            
    return None # No mother found

# --- MAIN EXECUTION ---

def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: '{INPUT_FILE}' not found.")
        return

    print(f"Reading {INPUT_FILE}...")
    df = pd.read_csv(INPUT_FILE, low_memory=False)
    
    # Count rows where contact_mother is empty but contact_parents has data
    empty_mother_mask = (df['contact_mother'].isna()) & (df['contact_parents'].notna())
    rows_to_process = empty_mother_mask.sum()
    
    print(f"Found {rows_to_process} rows with empty 'contact_mother' but populated 'contact_parents'")
    
    if rows_to_process == 0:
        print("No rows to process. Exiting.")
        return
    
    # Apply the extraction logic only to rows where contact_mother is empty
    print("Extracting mother names from 'contact_parents'...")
    df.loc[empty_mother_mask, 'contact_mother'] = df.loc[empty_mother_mask, 'contact_parents'].apply(extract_mother)
    
    # Count how many mothers were successfully extracted
    mothers_extracted = df.loc[empty_mother_mask, 'contact_mother'].notna().sum()
    print(f"Successfully extracted {mothers_extracted} mother names out of {rows_to_process} candidates.")

    # Save the file
    df.to_csv(OUTPUT_FILE, index=False)
    print(f"Successfully saved to '{OUTPUT_FILE}'")

if __name__ == "__main__":
    main()