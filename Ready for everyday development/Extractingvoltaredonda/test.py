import requests
import pandas as pd
import time

# --- Configuration ---
base_url = "https://www2.voltaredonda.rj.gov.br/smsp/mod/funeraria/mod/public/server_processing.php"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.93 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://www2.voltaredonda.rj.gov.br/smsp/mod/funeraria/"
}

# --- Request Parameters (Full) ---
base_params = {
    'columns[0][data]': '', 'columns[0][name]': '', 'columns[0][searchable]': 'true', 'columns[0][orderable]': 'false', 'columns[0][search][value]': '', 'columns[0][search][regex]': 'false',
    'columns[1][data]': 'ADICIONADO', 'columns[1][name]': '', 'columns[1][searchable]': 'true', 'columns[1][orderable]': 'true', 'columns[1][search][value]': '', 'columns[1][search][regex]': 'false',
    'columns[2][data]': 'FALECIMENTO', 'columns[2][name]': '', 'columns[2][searchable]': 'true', 'columns[2][orderable]': 'true', 'columns[2][search][value]': '', 'columns[2][search][regex]': 'false',
    'columns[3][data]': 'NOME', 'columns[3][name]': '', 'columns[3][searchable]': 'true', 'columns[3][orderable]': 'true', 'columns[3][search][value]': '', 'columns[3][search][regex]': 'false',
    'columns[4][data]': 'SEXO', 'columns[4][name]': '', 'columns[4][searchable]': 'true', 'columns[4][orderable]': 'true', 'columns[4][search][value]': '', 'columns[4][search][regex]': 'false',
    'columns[5][data]': 'IDADE', 'columns[5][name]': '', 'columns[5][searchable]': 'true', 'columns[5][orderable]': 'true', 'columns[5][search][value]': '', 'columns[5][search][regex]': 'false',
    'columns[6][data]': 'NATURALIDADE', 'columns[6][name]': '', 'columns[6][searchable]': 'true', 'columns[6][orderable]': 'true', 'columns[6][search][value]': '', 'columns[6][search][regex]': 'false',
    'columns[7][data]': 'BAIRRO', 'columns[7][name]': '', 'columns[7][searchable]': 'true', 'columns[7][orderable]': 'true', 'columns[7][search][value]': '', 'columns[7][search][regex]': 'false',
    'columns[8][data]': 'FUNERARIA', 'columns[8][name]': '', 'columns[8][searchable]': 'true', 'columns[8][orderable]': 'true', 'columns[8][search][value]': '', 'columns[8][search][regex]': 'false',
    'columns[9][data]': 'PROCENTE', 'columns[9][name]': '', 'columns[9][searchable]': 'true', 'columns[9][orderable]': 'true', 'columns[9][search][value]': '', 'columns[9][search][regex]': 'false',
    'columns[10][data]': 'LOCVEL_DESCRICAO', 'columns[10][name]': '', 'columns[10][searchable]': 'true', 'columns[10][orderable]': 'true', 'columns[10][search][value]': '', 'columns[10][search][regex]': 'false',
    'columns[11][data]': 'LOCSEP_DESCRICAO', 'columns[11][name]': '', 'columns[11][searchable]': 'true', 'columns[11][orderable]': 'true', 'columns[11][search][value]': '', 'columns[11][search][regex]': 'false',
    'order[0][column]': '1',
    'order[0][dir]': 'desc',
    'search[value]': '',
    'search[regex]': 'false',
}

# --- Reusable Function to Fetch One Page ---
def fetch_page(start, length, draw):
    """
    Fetches one page of data.
    Returns:
    - a DataFrame on success
    - "EMPTY" if no records are returned
    - "ERROR" if a 500 error occurs
    """
    print(f"Fetching {length} records starting at {start}...")
    
    params = base_params.copy()
    params['draw'] = draw
    params['start'] = start
    params['length'] = length
    params['_'] = int(time.time() * 1000)
    
    try:
        response = requests.get(base_url, headers=headers, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        records = data.get('data', [])
        
        if not records:
            return "EMPTY"
            
        df_page = pd.json_normalize(records)
        time.sleep(1) # Wait 1 second after a successful request
        return df_page

    except requests.exceptions.RequestException as e:
        print(f"  ...ERROR at {start} (length {length}): {e}. Skipping this block.")
        return "ERROR"
        
# --- Main Loop ---

# --- YOUR REQUESTED RANGES ---
# Batch 1: Start at 0, stop *before* 16500 (which is broken)
# Batch 2: Start at 30000, stop *before* 47000 (which is empty)
ranges_to_scrape = [(0, 16500), (30000, 47000)]

all_data_frames = []
page_size = 500
draw_counter = 1

for batch_start, batch_end in ranges_to_scrape:
    
    print(f"\n--- Starting Batch: {batch_start} to {batch_end} ---")
    current_start = batch_start
    
    while current_start < batch_end:
        result = fetch_page(current_start, page_size, draw_counter)
        
        if isinstance(result, pd.DataFrame):
            # This was a successful fetch
            all_data_frames.append(result)
        
        elif result == "EMPTY":
            # Server returned no data, end this batch
            print(f"No data returned at {current_start}. Stopping this batch.")
            break
            
        elif result == "ERROR":
            # A 500 error (or other) occurred.
            # The error was already printed. We just skip this block.
            pass
            
        # Move to the next page
        current_start += page_size
        draw_counter += 1

# --- Combine and Save ---
if all_data_frames:
    print("\nCombining all pages into one DataFrame...")
    df_complete = pd.concat(all_data_frames, ignore_index=True)
    
    output_filename = "all_data_structured_SKIPPING.csv"
    
    # --- Final check for duplicates ---
    initial_rows = len(df_complete)
    df_complete.drop_duplicates(inplace=True)
    final_rows = len(df_complete)
    
    df_complete.to_csv(output_filename, index=False, encoding='utf-8-sig')
    
    print(f"\n✅ Success! Saved {final_rows} unique rows to {output_filename}")
    if initial_rows > final_rows:
        print(f"  ...Note: Removed {initial_rows - final_rows} exact duplicate rows found during the process.")

else:
    print("No data was downloaded.")