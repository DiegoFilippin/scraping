import requests
import re
import json
import csv
from datetime import datetime # To format the date
import time # Import time to be polite
import os # To check if the CSV file exists

# --- Configuration ---
# We will request 36 items per page, as it's an option on the site.
# This reduces the total number of requests needed.
ITEMS_PER_PAGE = 36
BASE_URL = f"https://joaodecampos.com.br/necrologia?perpage={ITEMS_PER_PAGE}&order=1"
CSV_FILENAME = 'obituaries.csv'
STOP_THRESHOLD = 20 # Stop after 20 consecutive matches
# ---------------------

# Headers to mimic a browser visit
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36'
}

# List to store *only* new data
new_data_list = []

# --- Step 1: Load existing data (if any) ---
existing_data_list = []
existing_data_set = set()

if os.path.exists(CSV_FILENAME):
    try:
        with open(CSV_FILENAME, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            try:
                header = next(reader) # Read and skip header
                if header != ['name', 'place_of_death', 'date_of_death', 'age', 'UF'] and header != ['name', 'place_of_death', 'date_of_death', 'age']:
                   print("Warning: CSV header is unexpected. May not match data correctly.")
            except StopIteration:
                print("CSV file is empty.") # Will be treated as a fresh scrape
                
            for row in reader:
                existing_data_list.append(row)
                # Add only the first 4 columns to the set to match the comparison tuple
                existing_data_set.add(tuple(row[:4]))
        print(f"Loaded {len(existing_data_list)} existing rows from '{CSV_FILENAME}'.")
    except Exception as e:
        print(f"Warning: Could not read existing CSV '{CSV_FILENAME}'. {e}. Will perform a fresh scrape (this may take a long time).")
        existing_data_list = []
        existing_data_set = set()
else:
    print(f"No existing CSV found at '{CSV_FILENAME}'. Starting fresh scrape (this may take a long time).")

# --- Step 2: Loop through pages until stop condition is met ---
page_num = 1
consecutive_match_count = 0
stop_scraping = False

try:
    while not stop_scraping:
        print(f"Fetching page {page_num}...")
        page_url = f"{BASE_URL}&pagina={page_num}"
        
        try:
            # Make the request for the new page
            response = requests.get(page_url, headers=headers)
            response.raise_for_status()
            
            # --- Parse data from the page ---
            match = re.search(r'Necrologia\.data\s*=\s*({.*?});', response.text, re.DOTALL)
            
            if not match:
                print("  Could not find 'Necrologia.data' object. Assuming end of pages.")
                break # End of site
                
            json_string = match.group(1)
            data = json.loads(json_string)
            page_results = data.get('results', [])
            
            if not page_results:
                print("  No results found on this page. Assuming end of pages.")
                break # End of site
            
            print(f"  Processing {len(page_results)} items from page {page_num}...")
            
            # --- Process items on this page ---
            for item in page_results:
                try:
                    # 1. Extract Name
                    name = item.get('nome', 'N/A').strip()
                    
                    # 2. Extract Place of Death
                    cidade = item.get('cidade', '')
                    estado = item.get('estado', '')
                    place_of_death = f"{cidade.strip()}/{estado.strip()}" if cidade and estado else (cidade or estado or "N/A").strip()
                    
                    # 3. Extract Date of Death
                    date_of_death_raw = item.get('dataFalecimento', 'N/A')
                    date_of_death = 'N/A'
                    if date_of_death_raw != 'N/A':
                        # Parse the full datetime string and format it as 'DD/MM/YYYY'
                        try:
                            date_obj = datetime.strptime(date_of_death_raw, '%Y-%m-%d %H:%M:%S')
                            date_of_death = date_obj.strftime('%d/%m/%Y')
                        except ValueError:
                            date_of_death = date_of_death_raw.split(' ')[0] # Fallback
                    
                    # 4. Extract Age
                    age = item.get('idade', 'N/A')

                    current_row_list = [name, place_of_death, date_of_death, age, 'SP']
                    current_row_tuple = tuple(current_row_list[:4])

                    # --- The Core Update Logic ---
                    if current_row_tuple in existing_data_set:
                        consecutive_match_count += 1
                        # print(f"  Match {consecutive_match_count}/{STOP_THRESHOLD}: {name}") # Uncomment for debugging
                    else:
                        # This is a new row!
                        consecutive_match_count = 0 # Reset counter
                        new_data_list.append(current_row_list)
                        # print(f"  New item found: {name}") # Uncomment for debugging

                    if consecutive_match_count >= STOP_THRESHOLD:
                        print(f"\nFound {STOP_THRESHOLD} consecutive existing rows. Stopping scrape.")
                        stop_scraping = True
                        break # Break from inner loop (items on page)
                    # --- End of Core Update Logic ---

                except Exception as e:
                    print(f"    Error processing item '{item.get('nome', 'Unknown')}': {e}")
            
            if stop_scraping:
                break # Break from outer loop (pages)
            
            page_num += 1
            # Be polite to the server: wait 0.5 seconds between requests
            time.sleep(0.5) 
            
        except requests.exceptions.RequestException as e:
            print(f"  Error fetching page {page_num}: {e}. Stopping update.")
            stop_scraping = True # Stop on a network error
        except json.JSONDecodeError:
            print(f"  Failed to decode JSON on page {page_num}. Skipping page.")
            continue
        except Exception as e:
            print(f"  An unexpected error occurred on page {page_num}: {e}. Stopping update.")
            stop_scraping = True # Stop on other unexpected errors

    # --- Step 3: Write the final CSV file ---
    
    # Combine new data with old data, new data goes first
    final_data_list = new_data_list + existing_data_list
    
    with open(CSV_FILENAME, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        
        # Write the header row
        writer.writerow(['name', 'place_of_death', 'date_of_death', 'age', 'UF'])
        
        # Write all the data rows
        writer.writerows(final_data_list)
    
    print(f"\n--- Update Complete ---")
    if not new_data_list and not existing_data_list:
        print("No data was found or saved.")
    elif not new_data_list:
        print("No new rows found. File is already up-to-date.")
    else:
        print(f"Found and added {len(new_data_list)} new rows.")
    
    print(f"Total rows in '{CSV_FILENAME}' are now: {len(final_data_list)}.")

except Exception as e:
    print(f"A critical error occurred outside the main loop: {e}")