import requests
from bs4 import BeautifulSoup
import re
import csv
import sys
import time
import datetime
import os

print(f"--- Starting Scraper ---")

# --- Global File Definitions ---
MASTER_CSV_FILENAME = 'obituaries.csv'
CSV_HEADERS = ['Nome', 'Idade', 'Conjuge', 'Filiacao', 'Data do Falecimento', 'UF']

# Set a User-Agent header to mimic a browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- Helper Function ---
def extract_field(text, pattern):
    """Safely extracts data using regex."""
    match = re.search(pattern, text)
    if match:
        return match.group(1).strip()
    return ""

# --- CSV Helper Function ---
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

# --- Index Scraper (Corrected Version) ---
def get_page_one_article_links():
    """
    Scrapes ONLY page 1 of the index to find all article URLs.
    This version uses a LIST to preserve the page order.
    """
    url = "https://www.tribunapr.com.br/noticias/falecimentos/page/1/"
    
    # Use a list to preserve the order (newest to oldest)
    all_article_links = []
    # Use a set to track what we've added, to prevent duplicates
    seen_links = set()

    print(f"--- Starting Link Collection from Page 1 ---")
    print(f"Fetching links from: {url}")
    
    try:
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        articles_on_page = soup.select('article.cardnews--falecimentos')
        
        if not articles_on_page:
            print("  > No articles found on this page.")
            return [] # Return empty list

        for article in articles_on_page:
            a_tag = article.select_one('a.cardnews__postlink')

            if not a_tag or 'href' not in a_tag.attrs:
                continue
            
            link = a_tag['href']
            
            # Check if we've already seen this link
            if link not in seen_links:
                all_article_links.append(link) # Add to our list
                seen_links.add(link)           # Add to our tracker
            
        time.sleep(0.5)

    except requests.exceptions.RequestException as e:
        print(f"  > Error fetching index page {url}: {e}", file=sys.stderr)
            
    print(f"--- Finished Link Collection. Found {len(all_article_links)} unique article links. ---")
    # Return the list, which is now in the correct order
    return all_article_links

# --- Article Scraper ---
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

    # Try to find a sensible paragraph to skip, otherwise skip nothing
    text_to_skip = ""
    if all_paragraphs:
         text_to_skip = all_paragraphs[0].get_text(strip=True)

    paragraphs_to_scrape = all_paragraphs[1:] if all_paragraphs else []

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

        # Check if the name is valid AND does not contain 'obituário' (case-insensitive)
        if name and 'obituário' not in name.lower():
            scraped_data.append([name, age, conjuge, filiacao, falecimento])

    return scraped_data

# --- Main Execution ---
def main():
    # --- Step 1: Load existing names ---
    existing_names = load_existing_names(MASTER_CSV_FILENAME)

    # --- Step 2: Get Page 1 links (in the correct order) ---
    links_to_scrape = get_page_one_article_links()
    
    if not links_to_scrape:
        print("No articles from page 1 were found. Exiting.")
        return

    print(f"\n--- Starting Article Scraping ({len(links_to_scrape)} articles) ---")
    
    new_data_to_add = []
    
    # --- Consecutive duplicate counter logic ---
    consecutive_duplicates_found = 0
    stop_scraping = False
    
    # --- Step 3: Loop, scrape, and check for duplicates ---
    for i, link in enumerate(links_to_scrape):
        # If stop_scraping flag was set by the inner loop, break this outer loop
        if stop_scraping:
            break
            
        print(f"Scraping article {i+1}/{len(links_to_scrape)}: {link}")
        data_from_page = scrape_obituary_page(link)
        
        if not data_from_page:
            print(f"  > No entries found on this page.")
            continue

        new_entries_from_this_page = 0
        for entry in data_from_page:
            name = entry[0]
            
            # Check if name is not already in our set
            if name not in existing_names:
                # --- NEW ENTRY ---
                entry.append('PR')  # Add state
                new_data_to_add.append(entry)
                existing_names.add(name) # Add to set to prevent duplicates *within this run*
                new_entries_from_this_page += 1
                
                # Reset consecutive duplicate counter
                consecutive_duplicates_found = 0
            
            else:
                # --- DUPLICATE ENTRY ---
                consecutive_duplicates_found += 1
            
            # Check if we've hit the limit
            if consecutive_duplicates_found >= 20:
                print(f"  > STOPPING: Encountered {consecutive_duplicates_found} consecutive duplicates.")
                stop_scraping = True # Set flag to stop outer loop
                break # Break inner loop (processing entries on this page)
        
        if not stop_scraping:
             print(f"  > Found {len(data_from_page)} entries. Added {new_entries_from_this_page} new. (Consecutive duplicates: {consecutive_duplicates_found})")
        
        time.sleep(0.5)

    print("\n--- Finished Scraping All Articles ---")

    # --- Step 4: Write only new data to the master CSV ---
    if not new_data_to_add:
        print("No new entries found. Your file is already up-to-date.")
        return

    file_exists = os.path.isfile(MASTER_CSV_FILENAME)

    try:
        with open(MASTER_CSV_FILENAME, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            if not file_exists:
                writer.writerow(CSV_HEADERS)
            
            writer.writerows(new_data_to_add)
        
        print(f"\n✅ Success! Added {len(new_data_to_add)} new entries to '{MASTER_CSV_FILENAME}'.")

    except IOError as e:
        print(f"Error: Could not write to CSV file: {e}", file=sys.stderr)

# --- Run the scraper ---
if __name__ == "__main__":
    main()