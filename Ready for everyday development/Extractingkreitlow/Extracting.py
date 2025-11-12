import requests
from bs4 import BeautifulSoup
import csv
import time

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
    'Outras Informações' # A catch-all for other details
]

# --- Helper Functions ---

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
    
    all_records = []
    processed_links = set() # This set will store all links we've already processed to avoid duplicates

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
            if link in processed_links:
                print(f"  [Skipping] Already processed: {name} ({link})")
                continue
            
            # --- New Record ---
            processed_links.add(link) # Mark this link as processed
            
            # Basic record from list page
            record = {'Nome': name, 'Link': link}
            
            # Scrape detail page and update the record
            details = scrape_detail_page(link)
            record.update(details)
            
            all_records.append(record)
            
            # Be polite to the server
            time.sleep(0.1) 

    print(f"\n--- Scraping Finished ---")
    print(f"Total unique records found: {len(all_records)}")

    # --- Write to CSV ---
    if not all_records:
        print("No records to write. Exiting.")
        return

    print(f"Writing data to {OUTPUT_FILE}...")
    try:
        with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8-sig') as csvfile:
            # Using extrasaction='ignore' so it doesn't crash if a scraped key
            # is not in our FIELDNAMES (though we try to catch this with 'Outras Informações')
            writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES, extrasaction='ignore')
            
            writer.writeheader() # Write the header row
            writer.writerows(all_records) # Write all data rows
            
        print(f"--- Success! ---")
        print(f"All data saved to {OUTPUT_FILE}")
        
    except IOError as e:
        print(f"[Error] Could not write to file {OUTPUT_FILE}: {e}")

if __name__ == "__main__":
    main()