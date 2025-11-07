import requests
import pandas as pd
import time

# --- Configuration ---

# This is the base URL without the changing parameters
base_url = "https://www2.voltaredonda.rj.gov.br/smsp/mod/funeraria/mod/public/server_processing.php"

# Headers to make the request look like a browser
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.93 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest", # Often important for XHR requests
    "Referer": "https://www2.voltaredonda.rj.gov.br/smsp/mod/funeraria/" # Good practice
}

# --- Pagination Loop ---

all_data_frames = []  # A list to store the data from each page
current_page = 0
page_size = 500      # Let's ask for 500 records at a time. This is a safe number.
draw_counter = 1

while True:
    current_start = current_page * page_size
    
    # These are all the parameters from your URL.
    # We will only change 'draw', 'start', and 'length'.
    params = {
        'draw': draw_counter,
        'columns[0][data]': '',
        'columns[0][name]': '',
        'columns[0][searchable]': 'true',
        'columns[0][orderable]': 'false',
        'columns[0][search][value]': '',
        'columns[0][search][regex]': 'false',
        'columns[1][data]': 'ADICIONADO',
        # ... (all your other 'columns' parameters go here) ...
        # (I'll just copy the important ones from your URL)
        'columns[11][data]': 'LOCSEP_DESCRICAO',
        'columns[11][name]': '',
        'columns[11][searchable]': 'true',
        'columns[11][orderable]': 'false',
        'columns[11][search][value]': '',
        'columns[11][search][regex]': 'false',
        'search[value]': '',
        'search[regex]': 'false',
        '_': '1762344684164', # This is a cache-buster, can often be static or updated
        
        # --- The important parameters we are controlling ---
        'start': current_start,
        'length': page_size
    }

    print(f"Fetching page {current_page + 1} (records {current_start} to {current_start + page_size})...")
    
    try:
        response = requests.get(base_url, headers=headers, params=params)
        response.raise_for_status() # Check for errors (like 500)
        
        data = response.json()
        
        # Get the list of records
        records = data.get('data', [])
        
        # --- Check if we are done ---
        if not records:
            print("No more data returned. Reached the end.")
            break
            
        # --- Process the data ---
        df_page = pd.json_normalize(records)
        all_data_frames.append(df_page)
        
        # Update for next loop
        current_page += 1
        draw_counter += 1

        # (Optional) Be polite to the server, wait 1 second
        time.sleep(1)

    except requests.exceptions.RequestException as e:
        print(f"Error encountered: {e}")
        print("Stopping the scrape.")
        break
    except Exception as e:
        print(f"An error occurred processing the data: {e}")
        break

# --- Combine and Save ---
if all_data_frames:
    print("\nCombining all pages into one DataFrame...")
    df_complete = pd.concat(all_data_frames, ignore_index=True)
    
    # Add the total records counts (they are the same for all requests)
    df_complete['recordsTotal'] = data.get('recordsTotal', 'N/A')
    df_complete['recordsFiltered'] = data.get('recordsFiltered', 'N/A')
    
    output_filename = "all_data_structured_2.csv"
    df_complete.to_csv(output_filename, index=False, encoding='utf-8-sig')
    
    print(f"\n✅ Success! All {len(df_complete)} rows saved to {output_filename}")
    print(df_complete.head())
else:
    print("No data was downloaded.")