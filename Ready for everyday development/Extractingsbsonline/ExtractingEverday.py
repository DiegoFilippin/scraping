import requests
from bs4 import BeautifulSoup
import csv
import re
import os
from time import sleep

# Configuration
BASE_URL = "https://sbsonline.com.br/categoria/obituario/"
CSV_FILE = 'obituaries.csv'
MAX_PAGES = 11
STOP_LIMIT = 20  # Stop if 20 consecutive exact same records are scraped

def load_existing_data(file_path):
    """Loads existing data from the CSV file to check for duplicates."""
    unique_keys = set()
    if os.path.exists(file_path):
        try:
            with open(file_path, mode='r', newline='', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    # Build a key from the six relevant fields, using empty strings if missing
                    key = (
                        row.get('deceased_name', ''),
                        row.get('source_link', ''),
                        row.get('date_of_death', ''),
                        row.get('age', ''),
                        row.get('contact_generic_family', ''),
                        row.get('gender', ''),
                    )
                    unique_keys.add(key)
        except Exception as e:
            print(f"Warning: Could not read existing CSV file. Starting fresh. Error: {e}")
            
    return unique_keys

def format_brazilian_date(date_str):
    """Converts 'DD de mes de YYYY' (in Portuguese) to 'DD/MM/YYYY'."""
    try:
        # Mapping month names (Portuguese) to month numbers
        month_map = {
            'janeiro': '01', 'fevereiro': '02', 'março': '03', 'abril': '04',
            'maio': '05', 'junho': '06', 'julho': '07', 'agosto': '08',
            'setembro': '09', 'outubro': '10', 'novembro': '11', 'dezembro': '12'
        }
        # Clean up the string and split
        parts = date_str.strip().lower().split(' de ')
        
        # Expecting three parts: day, month_name, year
        if len(parts) != 3:
            return ""

        day = parts[0].zfill(2)
        month_name = parts[1]
        year = parts[2]
        
        month = month_map.get(month_name, '00')
        return f"{day}/{month}/{year}"
    except Exception:
        return ""

def scrape_detail_page(url):
    """
    Scrapes age, family contact, and gender from the detail page URL.
    Checks both <p> and <h2> tags for content.
    """
    details = {
        'age': '',
        'contact_generic_family': '',
        'gender': '' # Added gender
    }
    try:
        # Adding a small delay to be polite to the server
        sleep(0.5) 
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        # Target the main article content area (common class names for WP themes)
        article_content = soup.find('div', class_='entry-content') or \
                          soup.find('div', class_='bd-content-info') or \
                          soup.find('div', class_='post-content-bd')
        
        if not article_content:
            return details

        # Find all relevant content tags: paragraphs and h2 headings
        content_tags = article_content.find_all(['p', 'h2'])

        # Iterate through tags to extract Age, Family Contact, and Gender
        for tag in content_tags:
            text = tag.get_text(strip=True)

            # 1. Look for age and gender (often found together in the introductory sentence)
            if not details['age']:
                # The regex looks for "com {number} anos de idade"
                age_match = re.search(r'com\s+(\d+)\s+anos\s+de\s+idade', text, re.IGNORECASE)
                if age_match:
                    details['age'] = age_match.group(1)

            if not details['gender']:
                # Check for honorifics: Sra. (Female) or Sr. (Male)
                if 'Sra.' in text:
                    details['gender'] = 'Female'
                elif 'Sr.' in text:
                    details['gender'] = 'Male'

            # 2. Look for family contact: "Deixa enlutados:..."
            if text.lower().startswith('deixa enlutados') or text.lower().startswith('deixam enlutados'):
                details['contact_generic_family'] = text
            
            # Stop if all required fields are found
            if details['age'] and details['contact_generic_family'] and details['gender']:
                break

    except requests.exceptions.RequestException as e:
        print(f"Error fetching detail page {url}: {e}")
        
    return details


def main_scraper():
    """Main function to orchestrate the scraping process."""
    print("Starting Obituário scraper...")
    
    # 1. Load existing data for unique record checking
    unique_records_keys = load_existing_data(CSV_FILE)
    print(f"Loaded {len(unique_records_keys)} existing unique records from {CSV_FILE}.")

    # Track the last 20 records (as tuples of items) to check for consecutive duplicates
    last_20_records = []
    consecutive_duplicate_count = 0
    
    # CSV setup - Added 'gender'
    fieldnames = ['deceased_name', 'source_link', 'date_of_death', 'age', 'contact_generic_family', 'gender']
    
    # Check if we need to write headers (if file doesn't exist or is empty)
    write_header = not os.path.exists(CSV_FILE) or os.stat(CSV_FILE).st_size == 0
    
    try:
        # Open the CSV in append mode ('a')
        with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            
            if write_header:
                writer.writeheader()

            for page in range(1, MAX_PAGES + 1):
                url = BASE_URL
                if page > 1:
                    url = f"{BASE_URL}page/{page}/"

                print(f"\n--- Scraping Page {page}/{MAX_PAGES}: {url} ---")
                
                try:
                    # Fetch list page
                    response = requests.get(url, timeout=15)
                    response.raise_for_status()
                    soup = BeautifulSoup(response.content, 'html.parser')

                    # Find all article containers based on the provided snippet
                    articles = soup.find_all('div', class_='layout-wrap', role='article')

                    if not articles and page == 1:
                        print("Error: No articles found on the first page. Check selectors/website structure.")
                        break
                    elif not articles:
                        print(f"No more articles found on page {page}. Assuming end of content.")
                        break

                    for article in articles:
                        record = {}

                        # --- List Page Extraction ---
                        title_tag = article.select_one('h3.entry-title a')
                        date_tag = article.select_one('.post-date-bd span')
                        
                        if not title_tag or not date_tag:
                            print("Warning: Missing required link or date on an article. Skipping.")
                            continue
                            
                        # Extract deceased_name (removing "Falecimento; " or "Falecimento: ")
                        full_title = title_tag.get_text(strip=True)
                        # Handle semicolon, colon, or just space separators
                        name_cleaned = re.sub(r'^Falecimento[:;]?\s*', '', full_title, flags=re.IGNORECASE)
                        record['deceased_name'] = name_cleaned.strip()
                        
                        # Extract source_link
                        record['source_link'] = title_tag.get('href')

                        # Extract and format date_of_death (This is actually the post date)
                        date_br = date_tag.get_text(strip=True)
                        record['date_of_death'] = format_brazilian_date(date_br)
                        
                        # --- Detail Page Extraction ---
                        detail_data = scrape_detail_page(record['source_link'])
                        record.update(detail_data)

                        # Create a key for deduplication check using the six relevant fields
                        unique_key = (
                            record.get('deceased_name', ''),
                            record.get('source_link', ''),
                            record.get('date_of_death', ''),
                            record.get('age', ''),
                            record.get('contact_generic_family', ''),
                            record.get('gender', ''),
                        )

                        # --- Stopping Mechanism Check (20 consecutive exact same rows) ---
                        
                        # Create a tuple of sorted items for the current record to allow exact comparison
                        current_record_tuple = tuple(sorted(record.items()))
                        
                        # Check if the current record is an exact duplicate of the *immediately* previous one
                        if len(last_20_records) > 0 and current_record_tuple == last_20_records[-1]:
                            consecutive_duplicate_count += 1
                        else:
                            consecutive_duplicate_count = 0
                        
                        # Update the tracking list
                        last_20_records.append(current_record_tuple)
                        if len(last_20_records) > STOP_LIMIT:
                            last_20_records.pop(0) # Maintain size of 20
                            
                        # Check stop condition
                        if consecutive_duplicate_count >= STOP_LIMIT:
                            print(f"\n!!! STOPPING: Found {STOP_LIMIT} consecutive exact duplicate records. !!!")
                            return # Exit the function

                        # --- Deduplication and Writing to CSV ---
                        if unique_key not in unique_records_keys:
                            writer.writerow(record)
                            unique_records_keys.add(unique_key)
                            print(f"  + Added: {record['deceased_name']} ({record['date_of_death']}) - Age: {record['age']} - Gender: {record['gender']}")
                        else:
                            print(f"  - Skipped (Duplicate in CSV): {record['deceased_name']} ({record['date_of_death']})")

                    # Be kind to the server before fetching the next page
                    sleep(1)

                except requests.exceptions.HTTPError as e:
                    print(f"HTTP Error on page {page}: {e}. Stopping iteration.")
                    break
                except requests.exceptions.RequestException as e:
                    print(f"Connection Error on page {page}: {e}. Stopping iteration.")
                    break
                except Exception as e:
                    print(f"An unexpected error occurred during page {page} scraping: {e}")
                    break
                    
    except IOError as e:
        print(f"Error writing to CSV file: {e}")
        
    print(f"\nScraping complete. Total unique records tracked/saved: {len(unique_records_keys)}")

if __name__ == '__main__':
    main_scraper()