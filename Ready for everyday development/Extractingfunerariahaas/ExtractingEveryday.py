import requests
import csv
import time
import os
import re
from bs4 import BeautifulSoup

# --- Configuration ---
BASE_URL = "https://www.funerariahaas.com.br/obituario-dados"
LIMIT = 50
CSV_FILE = "haas_obituaries.csv"
MAX_CONSECUTIVE_DUPLICATES = 20

# Headers to make the request look like it's from a browser
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://www.funerariahaas.com.br/obituario/falecimentos/todos/blumenau/dia/mes/ano/"
}
# --- End Configuration ---

def load_existing_data(csv_file):
    """Loads existing data from the CSV to prevent re-scraping."""
    seen = set()
    if not os.path.exists(csv_file):
        print("No existing CSV file found. Starting fresh.")
        return seen

    try:
        with open(csv_file, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            try:
                header = next(reader) # Skip header
            except StopIteration:
                print("CSV file is empty. Starting fresh.")
                return seen # File exists but is empty
            
            # Find column indices to be robust
            try:
                data_idx = header.index('data')
                nome_idx = header.index('nome')
                link_idx = header.index('link')
            except ValueError as e:
                print(f"CSV header missing expected column: {e}. Starting fresh.")
                return set() # Return empty set if header is wrong

            for row in reader:
                if len(row) > max(data_idx, nome_idx, link_idx):
                    data_val = row[data_idx]
                    nome_val = row[nome_idx]
                    url_val = row[link_idx]
                    row_tuple = (data_val, nome_val, url_val)
                    seen.add(row_tuple)
                
    except (IOError, csv.Error) as e:
        print(f"Error reading {csv_file}: {e}. Starting fresh.")
        return set() # Return empty set on read error

    print(f"Loaded {len(seen)} existing records from {csv_file}.")
    return seen

def scrape_obituaries():
    """
    Scrapes obituary data from the Funeraria Haas API and saves to a CSV.
    """
    offset = 0
    # --- MODIFICATION: Load existing data first ---
    seen_rows = load_existing_data(CSV_FILE)
    
    consecutive_duplicates = 0
    running = True
    total_new_items = 0

    print(f"Starting scraper. Data will be appended to {os.path.abspath(CSV_FILE)}")

    try:
        # --- MODIFICATION: Open in 'a' (append) mode ---
        # Check if file is new to write header
        is_new_file = not os.path.exists(CSV_FILE) or os.path.getsize(CSV_FILE) == 0

        with open(CSV_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # --- MODIFICATION: Only write header if it's a new file ---
            if is_new_file:
                writer.writerow(['data', 'nome', 'link', 'idade'])

            while running:
                # Parameters for the GET request
                params = {
                    'cidade': '4202404', # Code for Blumenau
                    'dia': '',
                    'mes': '',
                    'ano': '',
                    'nome': '',
                    'limit': LIMIT,
                    'offset': offset,
                    'total': 0
                }

                print(f"Scraping offset {offset}...")

                try:
                    # Make the HTTP GET request
                    response = requests.get(BASE_URL, params=params, headers=HEADERS, timeout=10)
                    response.raise_for_status() # Raise an exception for bad status codes (4xx, 5xx)

                    data = response.json()

                except requests.exceptions.HTTPError as e:
                    print(f"HTTP Error: {e}")
                    break
                except requests.exceptions.JSONDecodeError:
                    print(f"Failed to decode JSON. Response text: {response.text[:200]}...")
                    break
                except requests.RequestException as e:
                    print(f"A request error occurred: {e}")
                    break

                # Get the list of obituaries from the JSON
                items = data.get('obitos')

                # Stop if the 'obitos' key is missing or the list is empty
                if not items:
                    print("No more 'obitos' data found. Stopping.")
                    break

                items_found_on_page = 0

                # Process each item in the list
                for item in items:
                    data_val = item.get('data')
                    nome_val = item.get('nome')
                    url_val = item.get('url')

                    # Skip if essential data is missing
                    if not all([data_val, nome_val, url_val]):
                        print(f"Skipping incomplete item: {item}")
                        continue
                    
                    # Clean up the name (remove leading/trailing spaces)
                    nome_val = nome_val.strip()

                    # Create a unique, hashable representation of the row
                    row_tuple = (data_val, nome_val, url_val)

                    # Check for duplicates
                    if row_tuple in seen_rows:
                        consecutive_duplicates += 1
                    else:
                        # This is a new item
                        consecutive_duplicates = 0 # Reset the counter
                        seen_rows.add(row_tuple)
                        
                        # --- NEW: Scrape the detail page for age ---
                        age_val = "N/A" # Default if not found
                        print(f"    -> Scraping details for: {nome_val}")
                        try:
                            # Make the request to the detail page
                            detail_response = requests.get(url_val, headers=HEADERS, timeout=10)
                            detail_response.raise_for_status()

                            # Parse the HTML
                            # Using 'lxml' as it's generally faster, but 'html.parser' is built-in
                            soup = BeautifulSoup(detail_response.text, 'lxml') 
                            
                            # Find the <p> tag with class="subtitulo"
                            subtitulo_tag = soup.find('p', class_='subtitulo')
                            
                            if subtitulo_tag:
                                subtitulo_text = subtitulo_tag.get_text()
                                
                                # Use regex to find the age: " (XX) anos"
                                match = re.search(r'(\d+)\s+anos', subtitulo_text)
                                if match:
                                    age_val = match.group(1) # Get the first captured group (the digits)
                                else:
                                    print(f"    -> WARN: Could not find age regex in text for {nome_val}")
                            else:
                                print(f"    -> WARN: Could not find 'p.subtitulo' tag on page: {url_val}")

                        except requests.RequestException as e:
                            print(f"    -> ERROR: Failed to scrape detail page {url_val}: {e}")
                        except Exception as e:
                            # Catch other potential errors during parsing
                            print(f"    -> ERROR: An unexpected error occurred during detail scrape: {e}")
                        # --- End new block ---
                        
                        writer.writerow([data_val, nome_val, url_val, age_val])
                        items_found_on_page += 1
                        total_new_items += 1

                    # Check the stopping condition
                    if consecutive_duplicates >= MAX_CONSECUTIVE_DUPLICATES:
                        print(f"Stopping after finding {MAX_CONSECUTIVE_DUPLICATES} consecutive duplicates.")
                        running = False
                        break # Break from the inner 'for' loop
                
                if not running:
                    break # Break from the outer 'while' loop

                print(f"Found {items_found_on_page} new items on this page.")

                # Increment the offset for the next page
                offset += LIMIT
                
                # Be polite to the server, wait a moment
                time.sleep(0.5)

    except IOError as e:
        print(f"Error writing to CSV file {CSV_FILE}: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

    print(f"\nScraping complete.")
    print(f"Total new items added this session: {total_new_items}")
    print(f"Data saved to {os.path.abspath(CSV_FILE)}")

if __name__ == "__main__":
    scrape_obituaries()