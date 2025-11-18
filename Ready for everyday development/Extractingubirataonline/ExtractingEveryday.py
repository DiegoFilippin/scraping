import requests
from bs4 import BeautifulSoup
import re
import csv
import sys
import time
from datetime import datetime, timedelta
import os

# --- Portuguese Month List (No longer used, but harmless to keep) ---
MESES_PT = [
    'dummy', 'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
    'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'
]

# Set a User-Agent header
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- NEW FUNCTION (Unchanged) ---
def load_existing_names(filename):
    """
    Reads the master CSV, returns a set of all names.
    If the file doesn't exist, it creates it with headers.
    """
    existing_names = set()
    csv_headers = ['Nome', 'Idade', 'Conjuge', 'Filiacao', 'Data do Falecimento', 'UF']

    # If file doesn't exist, create it with headers and return empty set
    if not os.path.exists(filename):
        print(f"Master file '{filename}' not found. Creating it with headers.")
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(csv_headers)
            return existing_names
        except IOError as e:
            print(f"FATAL: Could not create file {filename}: {e}", file=sys.stderr)
            return None # Indicate a fatal error

    # File exists, read all names from it
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            try:
                header = next(reader) # Skip header row
            except StopIteration:
                print("Warning: Master file is empty. Will append data.")
                return existing_names # File is empty, return empty set
                
            for row in reader:
                if row: # Ensure row is not empty
                    existing_names.add(row[0]) # Add the 'Nome'
    except IOError as e:
        print(f"FATAL: Could not read file {filename}: {e}", file=sys.stderr)
        return None # Indicate a fatal error
    
    return existing_names

# --- HELPER FUNCTION (Unchanged) ---
def extract_field(text, pattern):
    match = re.search(pattern, text)
    if match:
        return match.group(1).strip()
    return ""

# --- get_article_links_and_dates (Unchanged) ---
# We still use this to get all links, just ignore the date it returns
def get_article_links_and_dates(search_url, headers):
    articles_info = []
    try:
        response = requests.get(search_url, headers=headers)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error: Could not fetch search page {search_url}: {e}", file=sys.stderr)
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    all_articles = soup.find_all('article', class_='post-list')

    for article in all_articles:
        link_tag = article.find('a')
        if not (link_tag and link_tag.has_attr('href')):
            continue
        
        link = link_tag['href']
        found_date_str = "" # We don't need the date, but the function finds it
        
        all_li_tags = article.find_all('li', class_='list-inline-item')
        
        for li_tag in all_li_tags:
            if li_tag.find('a') is None:
                found_date_str = li_tag.get_text(strip=True).lower()
                break 

        # We append ALL articles, regardless of date
        articles_info.append((link, found_date_str))

    return articles_info

# --- scrape_article_page (Unchanged) ---
def scrape_article_page(url, headers):
    print(f"  > Scraping article: {url}")
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"    Error: Could not fetch URL: {e}", file=sys.stderr)
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    all_paragraphs = soup.find_all('p')

    if not all_paragraphs:
        print("    Warning: No <p> tags found on this page.")
        return []

    text_to_skip = ""
    for p in all_paragraphs:
        text_to_skip = p.get_text(strip=True)
        if text_to_skip:  
            break 
    
    if not text_to_skip:
        print("    Warning: All <p> tags on this page are empty.")
        return []
        
    print(f"    > Will skip any paragraphs matching: '{text_to_skip[:50]}...'")

    scraped_data = []

    for p in all_paragraphs:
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

        if age == "" and conjuge == "" and filiacao == "" and falecimento == "":
             print(f"    > Skipping entry with only a name and no data: {name}")
             continue

        scraped_data.append([name, age, conjuge, filiacao, falecimento])
        
    if not scraped_data:
        print(f"    Warning: No obituary data found in <p> tags for this article.")

    return scraped_data

# --- MAIN EXECUTION (MODIFIED) ---
if __name__ == "__main__":
    
    # --- 1. Configuration (MODIFIED) ---
    PAGE_1_URL = "https://www.ubirataonline.com.br/?s=obitu"
    MASTER_CSV_FILE = 'obituaries.csv' # Master file
    STOP_AFTER_CONSECUTIVE_DUPLICATES = 20 # New variable
    
    new_entries_to_add = []
    consecutive_duplicate_count = 0
    stop_scraping = False

    print("--- Starting Scraper ---")

    # --- 2. Load existing names from master file ---
    existing_names = load_existing_names(MASTER_CSV_FILE)
    if existing_names is None:
        print("Exiting due to file system error.")
        sys.exit(1) # Exit the script if we can't read/write the file

    print(f"Loaded {len(existing_names)} existing names from '{MASTER_CSV_FILE}'.")
    print(f"\n[+] Scraping all articles from Page 1: {PAGE_1_URL}")

    # --- 3. Get all article links from page 1 ---
    articles_on_page = get_article_links_and_dates(PAGE_1_URL, HEADERS)

    if not articles_on_page:
        print("  > No articles found on this page. Exiting.")
        sys.exit(0)
    
    print(f"  > Found {len(articles_on_page)} articles. Scraping from newest to oldest...")
    
    # --- 4. Scrape and check each article one by one ---
    for link, date_str in articles_on_page:
        
        data_from_article = scrape_article_page(link, HEADERS)
        
        if not data_from_article:
            print(f"    > No data returned from article. Checking next article.")
            time.sleep(1)
            continue # Move to the next article

        # Check each entry *within* this article
        for entry in data_from_article:
            name = entry[0]
            
            if name in existing_names:
                # This is a duplicate
                consecutive_duplicate_count += 1
                print(f"    > Duplicate found: {name} (Consecutive: {consecutive_duplicate_count})")
                
                # Check if we've hit the stop limit
                if consecutive_duplicate_count >= STOP_AFTER_CONSECUTIVE_DUPLICATES:
                    print(f"\n[!] Reached {STOP_AFTER_CONSECUTIVE_DUPLICATES} consecutive duplicates. Stopping scrape.")
                    stop_scraping = True
                    break # Stop checking entries in *this* article
            
            else:
                # This is a new entry
                print(f"    > NEW entry found: {name}")
                consecutive_duplicate_count = 0 # Reset the counter
                entry.append('PR')  # Add state
                new_entries_to_add.append(entry)
                # Add to set to avoid duplicates *from this same run*
                existing_names.add(name) 
        
        if stop_scraping:
            break # Stop checking *all* articles
            
        time.sleep(1) # Wait 1 second between scraping articles

    # --- 5. Write all new entries found to CSV ---
    if not new_entries_to_add:
        print(f"\n--- Scraper Finished: No new obituary data was found. ---")
    else:
        print(f"\n--- Scraper Finished: Found {len(new_entries_to_add)} new entries. Appending to '{MASTER_CSV_FILE}'... ---")
        try:
            # Open in 'a' (append) mode
            with open(MASTER_CSV_FILE, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                # DO NOT write headers, just the new data
                writer.writerows(new_entries_to_add)
            
            print(f"\nSuccess! Appended {len(new_entries_to_add)} new entries to '{MASTER_CSV_FILE}'.")

        except IOError as e:
            print(f"Error: Could not append to CSV file: {e}", file=sys.stderr)