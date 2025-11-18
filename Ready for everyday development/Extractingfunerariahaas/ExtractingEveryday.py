import requests
import csv
import time
import os
import re
from bs4 import BeautifulSoup
from lxml import html # Using lxml for parsing

# --- Configuration ---
# The API endpoint that provides the JSON data
BASE_URL = "https://www.funerariahaas.com.br/obituario-dados"
# The page we are 'referring' from, as required by the server
REFERER_URL = "https://www.funerariahaas.com.br/obituario/falecimentos/todos/"

LIMIT = 50
CSV_FILE = "obituaries.csv"
MAX_CONSECUTIVE_DUPLICATES = 20 # Stop after finding this many old entries in a row

# Headers to make the request look like it's from a browser
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": REFERER_URL 
}
# --- End Configuration ---

def load_existing_data(csv_file):
    """
    Loads existing unique identifiers from the CSV to prevent re-scraping and duplicates.
    We use (data, nome, link) as a unique key.
    """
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
                # We only need the columns that form our unique key
                data_idx = header.index('data')
                nome_idx = header.index('nome')
                link_idx = header.index('link')
            except ValueError as e:
                print(f"CSV header missing expected column: {e}. Re-creating file.")
                # If header is wrong, we can't trust the file.
                # Easiest to just start over. A more complex solution
                # could rename/backup the old file.
                return set() 

            for row in reader:
                # Ensure row has enough columns before accessing
                if len(row) > max(data_idx, nome_idx, link_idx):
                    data_val = row[data_idx]
                    nome_val = row[nome_idx]
                    url_val = row[link_idx]
                    # Add the unique tuple to our 'seen' set
                    row_tuple = (data_val, nome_val, url_val)
                    seen.add(row_tuple)
                
    except (IOError, csv.Error) as e:
        print(f"Error reading {csv_file}: {e}. Starting fresh.")
        return set() # Return empty set on read error

    print(f"Loaded {len(seen)} existing records from {csv_file}.")
    return seen

def get_age_from_detail_page(url):
    """
    Scrapes the detail page (URL) to find the age.
    Returns the age as a string or "N/A".
    """
    try:
        # Make the request to the detail page
        detail_response = requests.get(url, headers=HEADERS, timeout=10)
        detail_response.raise_for_status()

        # Parse the HTML using lxml's parser
        soup = BeautifulSoup(detail_response.text, 'lxml') 
        
        # Find the <p> tag with class="subtitulo"
        subtitulo_tag = soup.find('p', class_='subtitulo')
        
        if subtitulo_tag:
            subtitulo_text = subtitulo_tag.get_text()
            
            # Use regex to find the age: " (XX) anos" or " XX anos"
            # \s* matches zero or more whitespace characters
            match = re.search(r'(\d+)\s+anos', subtitulo_text)
            if match:
                return match.group(1) # Get the first captured group (the digits)
            else:
                print(f"    -> WARN: Could not find age regex in text for {url}")
                return "N/A"
        else:
            print(f"    -> WARN: Could not find 'p.subtitulo' tag on page: {url}")
            return "N/A"

    except requests.RequestException as e:
        print(f"    -> ERROR: Failed to scrape detail page {url}: {e}")
        return "N/A"
    except Exception as e:
        # Catch other potential errors during parsing
        print(f"    -> ERROR: An unexpected error occurred during detail scrape: {e}")
        return "N/A"

def scrape_obituaries():
    """
    Scrapes obituary data from the Funeraria Haas API and saves to a CSV.
    """
    offset = 0
    # Load all existing records to avoid duplicates
    seen_rows = load_existing_data(CSV_FILE)
    
    consecutive_duplicates = 0
    running = True
    total_new_items = 0

    print(f"Starting scraper. Data will be appended to {os.path.abspath(CSV_FILE)}")

    try:
        # Check if file is new to write header
        is_new_file = not os.path.exists(CSV_FILE) or os.path.getsize(CSV_FILE) == 0

        # Open in 'a' (append) mode
        with open(CSV_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Only write header if it's a new file
            if is_new_file:
                writer.writerow(['data', 'nome', 'link', 'idade', 'UF'])

            while running:
                # Parameters for the GET request
                params = {
                    'cidade': '', # Code for Blumenau
                    'dia': '',
                    'mes': '',
                    'ano': '',
                    'nome': '',
                    'limit': LIMIT,
                    'offset': offset,
                    'total': 0 # This parameter seems to be used by the site, good to include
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

                    # --- Check for duplicates ---
                    if row_tuple in seen_rows:
                        consecutive_duplicates += 1
                        # print(f"  -> Duplicate found: {nome_val}") # Uncomment for debugging
                    else:
                        # This is a new item
                        consecutive_duplicates = 0 # Reset the counter
                        seen_rows.add(row_tuple)
                        
                        print(f"    -> New entry: {nome_val}. Scraping details...")
                        
                        # --- Scrape the detail page for age ---
                        age_val = get_age_from_detail_page(url_val)
                        
                        # Write the new row to the CSV
                        writer.writerow([data_val, nome_val, url_val, age_val, 'SC'])
                        items_found_on_page += 1
                        total_new_items += 1
                        
                        # Short pause after scraping a detail page
                        time.sleep(0.2) 

                    # Check the stopping condition
                    if consecutive_duplicates >= MAX_CONSECUTIVE_DUPLICATES:
                        print(f"\nStopping after finding {MAX_CONSECUTIVE_DUPLICATES} consecutive duplicates.")
                        running = False
                        break # Break from the inner 'for' loop
                
                if not running:
                    break # Break from the outer 'while' loop

                print(f"Found {items_found_on_page} new items on this page.")

                # Increment the offset for the next page
                offset += LIMIT
                
                # Be polite to the server, wait a moment between API calls
                time.sleep(0.5)

    except IOError as e:
        print(f"Error writing to CSV file {CSV_FILE}: {e}")
    except KeyboardInterrupt:
        print("\nScraping interrupted by user.")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

    print(f"\nScraping complete.")
    print(f"Total new items added this session: {total_new_items}")
    print(f"Data saved to {os.path.abspath(CSV_FILE)}")

if __name__ == "__main__":
    scrape_obituaries()