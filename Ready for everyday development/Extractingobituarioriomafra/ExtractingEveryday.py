import requests
from bs4 import BeautifulSoup
import csv
import re # Import regex
import time # Import time
import os.path # Import for checking if file exists

def load_existing_data(output_file):
    """Loads existing data from the CSV file into a set for fast lookup."""
    existing_rows = set()
    if not os.path.exists(output_file):
        print("No existing CSV file found. Will create a new one.")
        return existing_rows

    try:
        with open(output_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader) # Skip the header row
            for row in reader:
                if row: # Ensure row is not empty
                    # Store as a tuple (name, idade, data_falecimento)
                    existing_rows.add(tuple(row))
        print(f"Loaded {len(existing_rows)} existing records from {output_file}.")
    except Exception as e:
        print(f"Error reading {output_file}: {e}. Starting with an empty set.")
        # This could happen if file is empty or corrupt
        return set()
    
    return existing_rows

def scrape_and_update_all(url, output_file):
    """
    Scrapes a single, large obituary page, compares against existing data,
    and appends only new entries to the CSV file.
    """
    
    # Headers to mimic a real browser visit
    http_headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    csv_headers = ['name', 'idade', 'data_do_falecimento', 'UF']
    
    # 1. Load existing data
    existing_rows_set = load_existing_data(output_file)
    
    # 2. Initialize list for new entries
    new_rows_to_add = []

    print(f"--- Scraping All Entries From: {url} ---")

    try:
        # 3. Fetch and Parse the single page
        start_fetch_time = time.time()
        response = requests.get(url, headers=http_headers, timeout=30) # Increased timeout for large page
        response.raise_for_status() # Stop on bad status (404, 500)
        print(f"Website fetched successfully in {time.time() - start_fetch_time:.2f}s. Size: {len(response.content) / (1024 * 1024):.2f} MB.")

        start_parse_time = time.time()
        print("Parsing HTML with 'lxml'...")
        soup = BeautifulSoup(response.content, 'lxml')
        obituaries = soup.find_all('div', class_='obitos')
        print(f"HTML parsing complete in {time.time() - start_parse_time:.2f}s.")

        if not obituaries:
            print("No entries with class='obitos' found on the page. Exiting.")
            return

        print(f"Found {len(obituaries)} total entries. Processing and checking for duplicates...")
        total_duplicates_found = 0
        total_new_entries = 0

        # 4. Process all entries on the page
        for i, entry in enumerate(obituaries):
            name = 'N/A'
            idade = 'N/A'
            data_falecimento = 'N/A'
            
            if (i + 1) % 50 == 0:
                print(f"  ...processed {i + 1} / {len(obituaries)} entries...")

            try:
                # Extract data using the same logic as before
                h2_tag = entry.find('h2', class_='tittle')
                if h2_tag:
                    name = h2_tag.text.strip()
                
                b_idade_tag = entry.find('b', string=re.compile(r'Idade:'))
                if b_idade_tag:
                    full_text = b_idade_tag.parent.text
                    idade_part = full_text.split(':', 1)[-1].strip()
                    idade = idade_part.split(' ')[0]

                b_data_tag = entry.find('b', string=re.compile(r'Data do Falecimento:'))
                if b_data_tag:
                    full_text = b_data_tag.parent.text
                    data_part = full_text.split(':', 1)[-1].strip()
                    data_falecimento = data_part.split(' ')[0]
                
                # Create a tuple for comparison
                row_tuple = (name, idade, data_falecimento)

                # 5. Check for duplicates
                if row_tuple not in existing_rows_set:
                    # This is a new entry
                    # print(f"  + New Entry: {name}") # This might be too noisy
                    new_rows_to_add.append([name, idade, data_falecimento, 'SC'])
                    existing_rows_set.add(row_tuple) # Add to set to avoid dupes in this run
                    total_new_entries += 1
                else:
                    # This is a duplicate
                    total_duplicates_found += 1
            
            except Exception as e:
                print(f"Error parsing an entry (Name: {name}): {e}")
        
        print(f"Processing complete. Found {total_new_entries} new entries and {total_duplicates_found} existing duplicates.")

    except requests.exceptions.RequestException as e:
        print(f"Error fetching website: {e}. Stopping.")
        return
    except Exception as e:
        print(f"An unexpected error occurred: {e}. Stopping.")
        return

    # 6. After the loop, write all new data
    if not new_rows_to_add:
        print("\nScraping complete. No new entries found to add.")
        return

    print(f"\nScraping complete. Found {len(new_rows_to_add)} new entries.")
    
    # Check if the file is new, so we know to add headers
    file_exists = os.path.exists(output_file)
    
    try:
        with open(output_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write header row ONLY if the file is brand new
            if not file_exists:
                writer.writerow(csv_headers)
            
            # Write all the new rows
            writer.writerows(new_rows_to_add)
        
        print(f"Successfully appended new data to {output_file}.")
    except Exception as e:
        print(f"Error writing to {output_file}: {e}")


# --- Main execution ---
if __name__ == "__main__":
    TARGET_URL = 'https://obituarioriomafra.com.br/TODOS-OBITOS'
    OUTPUT_CSV_FILE = 'obituaries.csv'
    scrape_and_update_all(TARGET_URL, OUTPUT_CSV_FILE)