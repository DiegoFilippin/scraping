import requests
import pandas as pd
import time
import os

# --- Configuration ---
OUTPUT_FILENAME = "obituaries.csv"
BASE_URL = "https://www2.voltaredonda.rj.gov.br/smsp/mod/funeraria/mod/public/server_processing.php"
PAGE_SIZE = 500  # How many records to fetch per request. 500 is a safe number.
STOP_THRESHOLD = 20 # Stop after finding this many consecutive old records

# --- 1. Load Existing Data (if any) ---

def load_existing_data(filename):
    """Loads the existing CSV, returns a set of names and the full DataFrame."""
    if not os.path.exists(filename):
        print("No existing data file found. Starting a full scrape.")
        return set(), pd.DataFrame()
        
    print(f"Loading existing data from {filename}...")
    try:
        old_df = pd.read_csv(filename)
        # Use 'OS_FALECIDO' for the check.
        existing_names = set(old_df['OS_FALECIDO'].astype(str))
        print(f"Loaded {len(existing_names)} unique names from previous run.")
        return existing_names, old_df
    except Exception as e:
        print(f"Error reading {filename}: {e}. Starting a fresh scrape.")
        return set(), pd.DataFrame()

# --- 2. Main Scraping Loop ---

def run_scraper(existing_names_set, old_df):
    """
    Scrapes the API until STOP_THRESHOLD consecutive duplicates are found.
    """
    
    all_new_dataframes = []  # A list to store *only new* data from this run
    current_page = 0
    draw_counter = 1
    consecutive_duplicates = 0
    stop_scraping = False

    # Headers to make the request look like a browser
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.93 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www2.voltaredonda.rj.gov.br/smsp/mod/funeraria/"
    }

    while not stop_scraping:
        current_start = current_page * PAGE_SIZE
        
        params = {
            'draw': draw_counter,
            'start': current_start,
            'length': PAGE_SIZE,
            'search[value]': '',
            'search[regex]': 'false',
            '_': int(time.time() * 1000), # Use current time for cache-busting
            
            # --- All the 'columns' parameters from your URL ---
            'columns[0][data]': '', 'columns[0][name]': '', 'columns[0][searchable]': 'true', 'columns[0][orderable]': 'false', 'columns[0][search][value]': '', 'columns[0][search][regex]': 'false',
            'columns[1][data]': 'ADICIONADO', 'columns[1][name]': '', 'columns[1][searchable]': 'true', 'columns[1][orderable]': 'false', 'columns[1][search][value]': '', 'columns[1][search][regex]': 'false',
            'columns[2][data]': 'OS_FALECIDO', 'columns[2][name]': '', 'columns[2][searchable]': 'true', 'columns[2][orderable]': 'false', 'columns[2][search][value]': '', 'columns[2][search][regex]': 'false',
            'columns[3][data]': 'APELIDO', 'columns[3][name]': '', 'columns[3][searchable]': 'true', 'columns[3][orderable]': 'false', 'columns[3][search][value]': '', 'columns[3][search][regex]': 'false',
            'columns[4][data]': 'OS_IDADE', 'columns[4][name]': '', 'columns[4][searchable]': 'true', 'columns[4][orderable]': 'false', 'columns[4][search][value]': '', 'columns[4][search][regex]': 'false',
            'columns[5][data]': 'OS_DTFALEC', 'columns[5][name]': '', 'columns[5][searchable]': 'true', 'columns[5][orderable]': 'false', 'columns[5][search][value]': '', 'columns[5][search][regex]': 'false',
            'columns[6][data]': 'OS_HORAOBITO', 'columns[6][name]': '', 'columns[6][searchable]': 'true', 'columns[6][orderable]': 'false', 'columns[6][search][value]': '', 'columns[6][search][regex]': 'false',
            'columns[7][data]': 'LOCALCORPO_DESC', 'columns[7][name]': '', 'columns[7][searchable]': 'true', 'columns[7][orderable]': 'false', 'columns[7][search][value]': '', 'columns[7][search][regex]': 'false',
            'columns[8][data]': 'LOCVEL_DESCRICAO', 'columns[8][name]': '', 'columns[8][searchable]': 'true', 'columns[8][orderable]': 'false', 'columns[8][search][value]': '', 'columns[8][search][regex]': 'false',
            'columns[9][data]': 'OS_DTSEPULTA', 'columns[9][name]': '', 'columns[9][searchable]': 'true', 'columns[9][orderable]': 'false', 'columns[9][search][value]': '', 'columns[9][search][regex]': 'false',
            'columns[10][data]': 'OS_HORASEPULTA', 'columns[10][name]': '', 'columns[10][searchable]': 'true', 'columns[10][orderable]': 'false', 'columns[10][search][value]': '', 'columns[10][search][regex]': 'false',
            'columns[11][data]': 'LOCSEP_DESCRICAO', 'columns[11][name]': '', 'columns[11][searchable]': 'true', 'columns[11][orderable]': 'false', 'columns[11][search][value]': '', 'columns[11][search][regex]': 'false',
        }

        print(f"Fetching page {current_page + 1} (records {current_start} to {current_start + PAGE_SIZE})...")
        
        try:
            response = requests.get(BASE_URL, headers=headers, params=params)
            response.raise_for_status() 
            data = response.json()
            records = data.get('data', [])
            
            # --- Check if we are done (no more data) ---
            if not records:
                print("No more data returned from server. Reached the end.")
                stop_scraping = True
                break

            # --- Process the data and check for duplicates ---
            df_page = pd.json_normalize(records)
            all_new_dataframes.append(df_page) # Add new data *before* checking
            
            for name in df_page['OS_FALECIDO'].astype(str):
                if name in existing_names_set:
                    consecutive_duplicates += 1
                    if consecutive_duplicates >= STOP_THRESHOLD:
                        print(f"Found {STOP_THRESHOLD} consecutive duplicates. Stopping scrape.")
                        stop_scraping = True
                        break
                else:
                    # This is a new record! Reset the counter.
                    consecutive_duplicates = 0
            
            if stop_scraping:
                break # Break from the main 'while' loop
            
            # Update for next loop
            current_page += 1
            draw_counter += 1
            
            print(f"Current consecutive duplicates: {consecutive_duplicates}")
            time.sleep(1) # Be polite to the server
            
        except requests.exceptions.RequestException as e:
            print(f"Error encountered: {e}. Stopping the scrape.")
            stop_scraping = True
        except Exception as e:
            print(f"An error occurred processing the data: {e}")
            stop_scraping = True
            
    # --- 3. Combine and Save ---
    if not all_new_dataframes:
        print("No new data was fetched on this run.")
        return

    print("Combining new data with old data...")
    df_new = pd.concat(all_new_dataframes, ignore_index=True)
    
    # Add record counts to the new data (will be the same for all new rows)
    df_new['recordsTotal'] = data.get('recordsTotal', 'N/A')
    df_new['recordsFiltered'] = data.get('recordsFiltered', 'N/A')
    df_new['UF'] = 'RJ'  # Add state column

    # Combine new data with the old DataFrame
    df_complete = pd.concat([df_new, old_df], ignore_index=True)
    
    # --- [NEW BLOCK] ---
    # --- CRITICAL: Remove exact duplicate rows ---
    rows_before = len(df_complete)
    print(f"Combined data has {rows_before} rows before de-duplication.")
    
    # This removes rows where *all* column values are identical.
    # It keeps the 'first' one encountered.
    df_complete = df_complete.drop_duplicates(keep='first')
    
    rows_after = len(df_complete)
    print(f"Removed {rows_before - rows_after} exact duplicate rows.")
    print(f"Data now has {rows_after} unique rows.")
    # --- [END NEW BLOCK] ---

    # Sort the data, e.g., by date
    try:
        # Convert to datetime to sort properly, handle errors
        df_complete['ADICIONADO_DT'] = pd.to_datetime(df_complete['ADICIONADO'], errors='coerce')
        df_complete = df_complete.sort_values(by='ADICIONADO_T', ascending=False).drop(columns=['ADICIONADO_DT'])
    except Exception:
        print("Could not sort by date. Saving as is.")

    # --- 4. Save to CSV ---
    try:
        df_complete.to_csv(OUTPUT_FILENAME, index=False, encoding='utf-8-sig')
        print(f"\n✅ Success! All {len(df_complete)} rows saved to {OUTPUT_FILENAME}")
        print(f"Added {len(df_new)} new records (before de-duplication).")
    except Exception as e:
        print(f"Failed to save final file: {e}")

# --- Run the scraper ---
if __name__ == "__main__":
    existing_names, old_dataframe = load_existing_data(OUTPUT_FILENAME)
    run_scraper(existing_names, old_dataframe)