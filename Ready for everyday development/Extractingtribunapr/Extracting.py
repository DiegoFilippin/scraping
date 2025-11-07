import requests
from bs4 import BeautifulSoup
import re
import csv
import sys
import time
import datetime
import os

# --- Date Calculation ---
# Use today's actual date
today = datetime.date.today()
yesterday = today - datetime.timedelta(days=1)
# Format (DD/MM/YYYY) for matching the H2 tag
YESTERDAY_DATE_STRING = yesterday.strftime("(%d/%m/%Y)")

print(f"--- Starting Daily Scraper ---")
print(f"Looking for articles from yesterday: {YESTERDAY_DATE_STRING}")

# --- Global File Definitions ---
MASTER_CSV_FILENAME = 'obituarios_completos.csv'
CSV_HEADERS = ['Nome', 'Idade', 'Conjuge', 'Filiacao', 'Data do Falecimento']

# Set a User-Agent header to mimic a browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- Helper Function (Unchanged) ---
def extract_field(text, pattern):
    """Safely extracts data using regex."""
    match = re.search(pattern, text)
    if match:
        return match.group(1).strip()
    return ""

# --- NEW Function (Unchanged) ---
def load_existing_names(filename):
    """
    Reads the master CSV and returns a set of all names already saved.
    """
    existing_names = set()
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            # Skip header
            next(reader, None)
            # Add all names (first column) to the set
            for row in reader:
                if row: # Make sure row is not empty
                    existing_names.add(row[0])
    except FileNotFoundError:
        print(f"Note: '{filename}' not found. A new file will be created.")
    except Exception as e:
        print(f"Error reading {filename}: {e}", file=sys.stderr)
        
    print(f"Loaded {len(existing_names)} existing names from CSV.")
    return existing_names

# --- Index Scraper (Unchanged) ---
def get_yesterdays_article_links():
    """
    Scrapes the index pages to find all article URLs from yesterday.
    """
    base_url_template = "https://www.tribunapr.com.br/noticias/falecimentos/page/{}/"
    all_links = set()
    page_num = 1
    keep_checking_pages = True

    print(f"--- Starting Link Collection for date: {YESTERDAY_DATE_STRING} ---")

    while keep_checking_pages:
        url = base_url_template.format(page_num)
        print(f"Fetching links from index page: {url}")
        
        found_match_on_current_page = False
        
        try:
            response = requests.get(url, headers=HEADERS)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')

            articles_on_page = soup.select('article.cardnews--falecimentos')
            
            if not articles_on_page:
                print("  > No articles found on this page. Stopping search.")
                keep_checking_pages = False
                continue

            for article in articles_on_page:
                h2_tag = article.select_one('h2.cardnews__title')
                a_tag = article.select_one('a.cardnews__postlink')

                if not h2_tag or not a_tag:
                    continue
                
                h2_text = h2_tag.get_text(strip=True)
                
                if YESTERDAY_DATE_STRING in h2_text:
                    if 'href' in a_tag.attrs:
                        link = a_tag['href']
                        all_links.add(link)
                        found_match_on_current_page = True
                        print(f"  > Match found: {link}")
                
            if not found_match_on_current_page:
                print("  > No articles from yesterday on this page. Stopping search.")
                keep_checking_pages = False
            
            page_num += 1
            time.sleep(0.5)

        except requests.exceptions.RequestException as e:
            print(f"  > Error fetching index page {url}: {e}", file=sys.stderr)
            keep_checking_pages = False
            
    print(f"--- Finished Link Collection. Found {len(all_links)} unique article links. ---")
    return list(all_links)

# --- Article Scraper (Updated) ---
def scrape_obituary_page(url):
    """
    Scrapes a single obituary article page and returns its data.
    """
    scraped_data = []
    
    try:
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"  > Error: Could not fetch article {url}: {e}", file=sys.stderr)
        return scraped_data

    soup = BeautifulSoup(response.text, 'html.parser')
    all_paragraphs = soup.find_all('p')

    if not all_paragraphs:
        return scraped_data

    text_to_skip = all_paragraphs[0].get_text(strip=True)
    paragraphs_to_scrape = all_paragraphs[1:]

    for p in paragraphs_to_scrape:
        full_text = p.get_text(strip=True)

        if not full_text or full_text == text_to_skip:
            continue

        strong_tag = p.find('strong')
        if not strong_tag:
            continue

        name = strong_tag.get_text(strip=True).rstrip(',')
        age = extract_field(full_text, r'(\d+)\s*ano\(s\)')
        conjuge = extract_field(full_text, r'Cônjuge:\s*(.*?)\.')
        filiacao = extract_field(full_text, r'Filiação:\s*(.*?)\.')
        filiacao = filiacao.replace(' e ', ', ')
        falecimento = extract_field(full_text, r'Data do Falecimento:\s*(\S+)')

        # <<< CHANGE IS HERE >>>
        # Check if the name is valid AND does not contain 'obituário' (case-insensitive)
        if name and 'obituário' not in name.lower():
            scraped_data.append([name, age, conjuge, filiacao, falecimento])

    return scraped_data

# --- Main Execution (Unchanged) ---
def main():
    # --- Step 1: Load existing names ---
    # This set will act as our memory of what's already saved
    existing_names = load_existing_names(MASTER_CSV_FILENAME)

    # --- Step 2: Get yesterday's links ---
    links_to_scrape = get_yesterdays_article_links()
    
    if not links_to_scrape:
        print("No articles from yesterday were found. Exiting.")
        return

    print(f"\n--- Starting Article Scraping ({len(links_to_scrape)} articles) ---")
    
    new_data_to_add = []
    
    # --- Step 3: Loop, scrape, and check for duplicates ---
    for i, link in enumerate(links_to_scrape):
        print(f"Scraping article {i+1}/{len(links_to_scrape)}: {link}")
        # data_from_page will now only contain valid, non-"obituario" names
        data_from_page = scrape_obituary_page(link)
        
        if not data_from_page:
            print(f"  > No entries found on this page.")
            continue

        new_entries_from_this_page = 0
        for entry in data_from_page:
            name = entry[0]
            # Check if name is not already in our set
            if name not in existing_names:
                new_data_to_add.append(entry)
                existing_names.add(name) # Add to set to prevent duplicates *within this run*
                new_entries_from_this_page += 1
        
        print(f"  > Found {len(data_from_page)} entries. Added {new_entries_from_this_page} new entries.")
        
        time.sleep(0.5)

    print("\n--- Finished Scraping All Articles ---")

    # --- Step 4: Write only new data to the master CSV ---
    if not new_data_to_add:
        print("No new entries found. Your file is already up-to-date.")
        return

    # Check if the file exists *before* opening it
    file_exists = os.path.isfile(MASTER_CSV_FILENAME)

    try:
        # Open in 'append' mode ('a')
        with open(MASTER_CSV_FILENAME, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # If the file didn't exist, write the header first
            if not file_exists:
                writer.writerow(CSV_HEADERS)
            
            # Write all the new rows
            writer.writerows(new_data_to_add)
        
        print(f"\n✅ Success! Added {len(new_data_to_add)} new entries to '{MASTER_CSV_FILENAME}'.")

    except IOError as e:
        print(f"Error: Could not write to CSV file: {e}", file=sys.stderr)

# --- Run the scraper ---
if __name__ == "__main__":
    main()