import requests
import pandas as pd
from bs4 import BeautifulSoup
import os

def get_text(element):
    """Helper function to safely get stripped text or an empty string."""
    if element:
        # Use .get_text() with a space separator and strip
        return ' '.join(element.stripped_strings)
    return ""

def load_existing_data(filename, columns):
    """Loads existing data from CSV into a set for fast lookup."""
    if not os.path.isfile(filename):
        print("📋 No existing file found. Will create a new one.")
        return set(), pd.DataFrame(columns=columns)

    print(f"Loading existing data from {filename}...")
    try:
        df_existing = pd.read_csv(filename, dtype=str)
        df_existing = df_existing.fillna("") # Replace NaN with empty string
        
        # Convert DataFrame rows to a set of tuples for O(1) lookup
        # We use a tuple of sorted items to make it hashable and consistent
        existing_records = set(
            tuple(sorted(row.items()))
            for row in df_existing.to_dict('records')
        )
        print(f"Found {len(existing_records)} existing records.")
        return existing_records, df_existing
    except pd.errors.EmptyDataError:
        print("⚠️ Existing file is empty. Will start fresh.")
        return set(), pd.DataFrame(columns=columns)
    except Exception as e:
        print(f"❌ Error loading {filename}: {e}. Starting fresh.")
        return set(), pd.DataFrame(columns=columns)

def scrape_obituarios():
    """
    Scrapes obituary data, compares against existing CSV, 
    and appends only new records.
    """
    url = "https://www3.pmfi.pr.gov.br/PSIPortal/SircofWeb/Formularios/wfrmSircObituario_Site.aspx"
    output_filename = 'obituaries.csv'
    
    # Define columns to ensure consistent order
    columns = [
        'name', 'age', 'Filiação', 'Profissão', 'Causa Mortis', 
        'Falecimento', 'Local do Falecimento', 'UF'
    ]
    
    # --- 1. Load Existing Data ---
    existing_records_set, df_existing = load_existing_data(output_filename, columns)
    
    # --- 2. Fetch New Data ---
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    print(f"🚀 Fetching data from {url}...")
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching the page: {e}")
        return

    soup = BeautifulSoup(response.content, 'html.parser')
    main_table = soup.find('table', id='wucSircObituario_DataList1_dtlFalecimentos')
    
    if not main_table:
        print("❌ Could not find the main data table.")
        return

    rows = main_table.find_all('tr', recursive=False)
    print(f"Found {len(rows)} total entries on the page. Checking for new data...")

    # --- 3. Process and Compare ---
    new_records_list = []
    consecutive_match_count = 0
    STOP_THRESHOLD = 20

    for row in rows:
        data = {}
        
        # Extract all fields as strings
        name_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblNome_'))
        data['name'] = get_text(name_tag)
        
        age_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblIdade_'))
        age_raw = get_text(age_tag)
        data['age'] = age_raw.split(' ')[0] if age_raw else ""
        
        filiacao_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblFiliacao0_'))
        filiacao_raw = get_text(filiacao_tag)
        data['Filiação'] = filiacao_raw.replace('&amp;', 'e') if filiacao_raw else ""
        
        profissao_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblProfissao0_'))
        data['Profissão'] = get_text(profissao_tag)
        
        causa_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_Label13_'))
        data['Causa Mortis'] = get_text(causa_tag)
        
        falecimento_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_Label14_'))
        data['Falecimento'] = get_text(falecimento_tag)
        
        local_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_Label15_'))
        data['Local do Falecimento'] = get_text(local_tag)
        
        # Add state
        data['UF'] = 'SP'
        
        # Skip if no name was found (empty row)
        if not data['name']:
            continue
            
        # Create a hashable tuple of the scraped data to check against the set
        data_tuple = tuple(sorted(data.items()))
        
        # --- 4. The Stop Logic ---
        if data_tuple in existing_records_set:
            # This is an OLD record
            consecutive_match_count += 1
            # print(f"Match {consecutive_match_count}: {data['name']}") # Uncomment for debugging
        else:
            # This is a NEW record
            consecutive_match_count = 0
            new_records_list.append(data)
            # print(f"NEW: {data['name']}") # Uncomment for debugging

        if consecutive_match_count >= STOP_THRESHOLD:
            print(f"\nFound {STOP_THRESHOLD} consecutive existing records. Stopping scrape.")
            break
            
    # --- 5. Save Results ---
    if not new_records_list:
        print("\n✅ No new records found. Your file is already up to date.")
        return

    print(f"\nFound {len(new_records_list)} new records. Appending to CSV...")
    
    # Convert the new records to a DataFrame
    df_new = pd.DataFrame(new_records_list, columns=columns)
    
    # Concatenate the new data on top of the old data
    df_combined = pd.concat([df_new, df_existing], ignore_index=True)
    
    # Save the combined DataFrame
    try:
        df_combined.to_csv(output_filename, index=False, encoding='utf-8-sig')
        print(f"✅ Success! {output_filename} has been updated.")
        print("\nNew records added:")
        print(df_new)
    except Exception as e:
        print(f"❌ Error saving file: {e}")

# --- Run the scraper ---
if __name__ == "__main__":
    scrape_obituarios()