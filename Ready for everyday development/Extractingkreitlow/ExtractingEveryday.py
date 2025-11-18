import requests
from bs4 import BeautifulSoup
import csv
import time
import os # <-- Added import os

# --- Configuration ---
BASE_URL = "https://kreitlow.com.br/obituario/"
TOTAL_PAGES = 255  # Total number of pages to scrape
OUTPUT_FILE = "obituaries.csv"

# Define the headers for the CSV file based on the required fields
# This ensures all columns are created, even if some data is missing for a record
CSV_FIELDNAMES = [
    'Nome',
    'Link',
    'Idade',
    'Conjuge',
    'Filhos(as)',
    'Genros',
    'Noras',  # Added Noras as it might be present
    'Netos(as)',
    'Bisnetos(as)', # Added Bisnetos as it might be present
    'Data e hora do Falecimento',
    'Local do Falecimento',
    'Outras Informações', # A catch-all for other details
    'UF'
]

# --- Helper Functions ---

def load_processed_links():
    """Reads the existing CSV file and returns a set of processed links."""
    processed = set()
    if not os.path.exists(OUTPUT_FILE):
        print(f"[Info] {OUTPUT_FILE} not found. Starting a new file.")
        return processed
        
    try:
        with open(OUTPUT_FILE, 'r', encoding='utf-8-sig') as f:
            # Use DictReader to easily access the 'Link' column
            reader = csv.DictReader(f)
            for row in reader:
                if 'Link' in row and row['Link']:
                    processed.add(row['Link'])
        print(f"[Info] Loaded {len(processed)} existing records from {OUTPUT_FILE}")
    except Exception as e:
        print(f"[Warning] Could not read {OUTPUT_FILE}: {e}. Starting with an empty list.")
        # If file is corrupt or unreadable, start fresh to avoid data loss
        return set()
        
    return processed

def get_soup(url):
    """Fetches a URL and returns a BeautifulSoup object."""
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()  # Raise an error for bad responses (4xx or 5xx)
        return BeautifulSoup(response.content, 'html.parser')
    except requests.exceptions.RequestException as e:
        print(f"  [Error] Could not fetch {url}: {e}")
        return None

def scrape_detail_page(detail_url):
    """Scrapes the individual obituary detail page."""
    print(f"  -> Scraping detail page: {detail_url}")
    detail_soup = get_soup(detail_url)
    if not detail_soup:
        return {}

    details = {}
    ul_details = detail_soup.find('ul', class_='details__list')
    
    if ul_details:
        for li in ul_details.find_all('li', recursive=False):
            key_span = li.find('span', class_='label__text')
            value_span = li.find('span', class_='label__value')
            
            if key_span and value_span:
                # Clean the key: remove ':', strip whitespace
                key = key_span.get_text(strip=True).replace(':', '').strip()
                
                # Clean the value: strip whitespace
                value = value_span.get_text(strip=True)
                
                # Assign to our details dictionary
                if key in CSV_FIELDNAMES:
                    details[key] = value
                else:
                    # If we find a key not in our main list, log it and add to 'Outras Informações'
                    print(f"    [Info] Found new field: '{key}'. Adding to 'Outras Informações'.")
                    other_info = details.get('Outras Informações', '')
                    details['Outras Informações'] = f"{other_info}{key}: {value}; ".strip()

    return details

# --- Main Scraper ---

def main():
    """Main function to run the scraper."""
    print(f"--- Starting Kreitlow Obituary Scraper ---")
    print(f"Scraping {TOTAL_PAGES} pages. Results will be saved to {OUTPUT_FILE}")
    
    all_records = [] # This will now only hold *new* records to be appended
    # Load links from existing CSV file
    processed_links = load_processed_links() 
    
    consecutive_duplicates = 0 # Counter for consecutive duplicates
    stop_scraping = False # Flag to stop all loops

    for page_num in range(1, TOTAL_PAGES + 1):
        # Page 1 is just the base URL, others are /page/N/
        if page_num == 1:
            page_url = BASE_URL
        else:
            page_url = f"{BASE_URL}page/{page_num}/"
            
        print(f"\n[Page {page_num}/{TOTAL_PAGES}] Scraping list page: {page_url}")
        
        list_soup = get_soup(page_url)
        if not list_soup:
            print(f"  [Warning] Skipping page {page_num} due to fetch error.")
            continue

        obituary_items = list_soup.find_all('div', class_='obituary__item')
        if not obituary_items:
            print(f"  [Info] No items found on page {page_num}. Possibly end of listings.")
            break # Stop if a page has no items

        for item in obituary_items:
            a_tag = item.find('h4', class_='title').find('a')
            
            if not a_tag:
                print("  [Warning] Could not find name/link tag for an item. Skipping.")
                continue
                
            name = a_tag.get_text(strip=True)
            link = a_tag['href']
            
            # --- De-duplication Check ---
            # This now checks against links loaded from the CSV and links scraped in this session
            if link in processed_links:
                print(f"  [Skipping] Already processed: {name} ({link})")
                consecutive_duplicates += 1
                print(f"    Consecutive duplicates: {consecutive_duplicates}/20")
                if consecutive_duplicates >= 20:
                    print(f"\n[Stopping] Reached 20 consecutive duplicates. Halting scrape.")
                    stop_scraping = True
                    break # Exit the items loop
                continue
            
            # --- New Record ---
            consecutive_duplicates = 0 # Reset counter on a new record
            processed_links.add(link) # Mark this link as processed
            
            # Basic record from list page
            record = {'Nome': name, 'Link': link}
            
            # Scrape detail page and update the record
            details = scrape_detail_page(link)
            record.update(details)
            record['UF'] = 'SC'  # Add state
            
            all_records.append(record)
            
            # Be polite to the server
            time.sleep(0.1) 

        if stop_scraping:
            break # Exit the page loop

    print(f"\n--- Scraping Finished ---")
    # Updated print message
    print(f"Total *new* unique records found this session: {len(all_records)}")

    # --- Write to CSV ---
    if not all_records:
        # Updated print message
        print("No new records to add. File is already up-to-date.")
        return

    # Check if file exists to determine if we need to write the header
    file_exists = os.path.exists(OUTPUT_FILE)

    print(f"Appending {len(all_records)} new records to {OUTPUT_FILE}...")
    try:
        # Open in 'a' (append) mode
        with open(OUTPUT_FILE, 'a', newline='', encoding='utf-8-sig') as csvfile:
            # Using extrasaction='ignore' so it doesn't crash if a scraped key
            # is not in our FIELDNAMES (though we try to catch this with 'Outras Informações')
            writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES, extrasaction='ignore')
            
            # Write header *only* if the file did not exist before
            if not file_exists:
                writer.writeheader() 
                
            writer.writerows(all_records) # Write all *new* data rows
            
        print(f"--- Success! ---")
        print(f"All new data appended to {OUTPUT_FILE}")
        
    except IOError as e:
        print(f"[Error] Could not write to file {OUTPUT_FILE}: {e}")

if __name__ == "__main__":
    main()