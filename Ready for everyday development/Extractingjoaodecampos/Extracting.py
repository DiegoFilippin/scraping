import requests
import re
import json
import csv
from datetime import datetime # To format the date
import time # Import time to be polite

# --- Configuration ---
# We will request 36 items per page, as it's an option on the site.
# This reduces the total number of requests needed.
ITEMS_PER_PAGE = 36
BASE_URL = f"https://joaodecampos.com.br/necrologia?perpage={ITEMS_PER_PAGE}&order=1"
# ---------------------

# Headers to mimic a browser visit
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36'
}

# List to store all the extracted data from all pages
all_data_list = []

def parse_page_data(text):
    """
    Finds and parses the Necrologia.data JSON from the page text.
    Returns the 'results' list and 'totalPages'.
    """
    match = re.search(r'Necrologia\.data\s*=\s*({.*?});', text, re.DOTALL)
    
    if not match:
        print("  Could not find 'Necrologia.data' object on this page. Skipping.")
        return [], 0
        
    json_string = match.group(1)
    
    try:
        data = json.loads(json_string)
        results = data.get('results', [])
        # 'totalPages' is a string in the JSON, so we convert to int
        total_pages = int(data.get('totalPages', 0)) 
        return results, total_pages
    except json.JSONDecodeError:
        print(f"  Failed to decode JSON. Skipping page.")
        return [], 0
    except Exception as e:
        print(f"  Error parsing JSON: {e}. Skipping page.")
        return [], 0

def process_results(results_list):
    """
    Processes a list of results and appends them to the main all_data_list.
    """
    global all_data_list
    page_data = []

    for item in results_list:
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
            # The 'idade' field is already just the number
            age = item.get('idade', 'N/A')

            # Add the extracted data to our list
            page_data.append([name, place_of_death, date_of_death, age])

        except Exception as e:
            print(f"    Error processing item '{item.get('nome', 'Unknown')}': {e}")
            
    all_data_list.extend(page_data)


try:
    # --- Step 1: Fetch the first page to get total page count ---
    print("Fetching page 1 to get total page count...")
    first_page_url = f"{BASE_URL}&pagina=1"
    response = requests.get(first_page_url, headers=headers)
    response.raise_for_status()
    
    first_page_results, total_pages = parse_page_data(response.text)
    
    if total_pages == 0:
        print("Could not determine total pages. Aborting.")
    else:
        print(f"Total pages found: {total_pages}. Processing page 1...")
        process_results(first_page_results)
        
        # --- Step 2: Loop through the remaining pages ---
        # Start from page 2 since we already did page 1
        for page_num in range(2, total_pages + 1):
            print(f"Fetching page {page_num}/{total_pages}...")
            
            page_url = f"{BASE_URL}&pagina={page_num}"
            
            try:
                # Make the request for the new page
                response = requests.get(page_url, headers=headers)
                response.raise_for_status()
                
                # Parse the data from this page
                page_results, _ = parse_page_data(response.text)
                
                if page_results:
                    process_results(page_results)
                    print(f"  Processed {len(page_results)} items from page {page_num}.")
                else:
                    print(f"  No results found on page {page_num}.")
                
                # Be polite to the server: wait 0.5 seconds between requests
                time.sleep(0.5) 
                
            except requests.exceptions.RequestException as e:
                print(f"  Error fetching page {page_num}: {e}. Skipping.")
                continue # Skip to the next page
            except Exception as e:
                print(f"  An unexpected error occurred on page {page_num}: {e}. Skipping.")
                continue

        # --- Step 3: Write the final CSV file ---
        csv_filename = 'necrologia_completo.csv'
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Write the header row
            writer.writerow(['name', 'place_of_death', 'date_of_death', 'age'])
            
            # Write all the data rows
            writer.writerows(all_data_list)
        
        print(f"\nSuccessfully scraped {len(all_data_list)} total records and saved to '{csv_filename}'.")

except requests.exceptions.RequestException as e:
    print(f"Error fetching first page: {e}")
except Exception as e:
    print(f"An error occurred: {e}")