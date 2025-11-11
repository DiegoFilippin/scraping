import csv
import re
import time
import os
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager

# --- Configuration ---
INPUT_CSV = "available_pages.csv"
OUTPUT_CSV = "scraped_data.csv"
CSV_HEADERS = ['name', 'date_of_birth', 'date_of_death', 'source_url']
URL_COLUMN_NAME = "Available_URL" # Column in available_pages.csv

# --- Helper: Read URLs from CSV ---

def read_urls_from_csv(filename):
    """
    Reads the list of URLs from the specified CSV file.
    """
    urls = []
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if URL_COLUMN_NAME in row:
                    urls.append(row[URL_COLUMN_NAME])
        if not urls:
            print(f"No URLs found in {filename} under column '{URL_COLUMN_NAME}'.")
        else:
            print(f"Loaded {len(urls)} URLs to scrape from {filename}.")
        return urls
    except FileNotFoundError:
        print(f"Error: The file {filename} was not found.")
        return []
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        return []

# --- Helper: Parse Data from Page ---

def parse_page_data(soup, url):
    """
    Finds all obituary entries on the page and extracts the data.
    """
    scraped_data = []
    
    # Find all main containers for obituary data
    # We use a lambda to find classes containing the specific bg color
    entries = soup.find_all('div', class_=lambda c: c and 'bg-[#f6f6f3]' in c and 'p-4' in c)
    
    for entry in entries:
        try:
            # --- Extract Name ---
            name_tag = entry.find('h2', class_='font-bold')
            name = name_tag.get_text(strip=True) if name_tag else 'N/A'
            
            # --- Extract Dates ---
            date_of_birth = 'N/A'
            date_of_death = 'N/A'
            
            # Find the container for both dates
            # We look for the div that has 'justify-between' and 'text-sm' (from your HTML)
            date_container = entry.find('div', class_=lambda c: c and 'justify-between' in c and 'text-sm' in c)
            
            if date_container:
                # Find all 'flex items-center' divs inside the container
                item_divs = date_container.find_all('div', class_='flex items-center')
                
                # The first one is DOB
                if len(item_divs) >= 1:
                    dob_span = item_divs[0].find('span', class_=lambda c: c and 'font-semibold' in c)
                    if dob_span:
                        date_of_birth = dob_span.get_text(strip=True)
                
                # The second one is DOD
                if len(item_divs) >= 2:
                    dod_span = item_divs[1].find('span', class_=lambda c: c and 'font-semibold' in c)
                    if dod_span:
                        date_of_death = dod_span.get_text(strip=True)
            
            scraped_data.append([name, date_of_birth, date_of_death, url])
            
        except Exception as e:
            print(f"Error parsing an entry: {e}")
            
    return scraped_data

# --- Main Scraper Function ---

def scrape_sites():
    """
    Main function to scrape obituaries using Selenium.
    It loops through URLs from a CSV and handles pagination within each URL.
    """
    
    # --- Setup Selenium ---
    print("Setting up Selenium WebDriver...")
    options = webdriver.ChromeOptions()
    options.add_argument("--headless") # Run in the background
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument('--disable-logging')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    
    try:
        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
    except Exception as e:
        print(f"Error setting up WebDriver: {e}")
        return

    wait = WebDriverWait(driver, 10) # 10 second wait
    
    # --- Get URLs to scrape ---
    urls_to_scrape = read_urls_from_csv(INPUT_CSV)
    if not urls_to_scrape:
        driver.quit()
        return
        
    # --- Setup CSV Output ---
    CONSECUTIVE_STOP_COUNT = 20
    existing_rows = set()
    file_existed = os.path.exists(OUTPUT_CSV)
    
    # --- Load existing data to prevent duplicates ---
    if file_existed:
        print(f"Loading existing data from {OUTPUT_CSV}...")
        try:
            with open(OUTPUT_CSV, 'r', newline='', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader) # Skip header
                for row in reader:
                    existing_rows.add(tuple(row))
            print(f"Loaded {len(existing_rows)} existing unique entries.")
        except Exception as e:
            print(f"Error reading {OUTPUT_CSV}: {e}. Starting fresh.")
            file_existed = False
    else:
        print(f"No existing {OUTPUT_CSV} found. Will create a new one.")

    total_records = 0
    
    try:
        with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write headers only if the file is new
            if not file_existed:
                writer.writerow(CSV_HEADERS)

            # --- Outer Loop: Iterate over all URLs from CSV ---
            for url in urls_to_scrape:
                print(f"\n--- Scraping URL: {url} ---")
                
                # Reset stop counter for each new URL
                consecutive_match_count = 0
                stop_scraping_this_url = False
                
                try:
                    driver.get(url)
                    page_number = 1
                    
                    # --- Inner Loop: Handle pagination *within* this URL ---
                    while True:
                        print(f"Scraping page {page_number}...")
                        
                        # Wait for the main data cards to be present
                        try:
                            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[class*='bg-[#f6f6f3]']")))
                        except TimeoutException:
                            print("No data cards found on page. Skipping this URL.")
                            break # Break inner loop, move to next URL
                        
                        # Give a moment for all JS to render
                        time.sleep(1.5) 
                        
                        soup = BeautifulSoup(driver.page_source, 'html.parser')
                        
                        # Parse all data from the current view
                        new_rows = parse_page_data(soup, url)
                        
                        if not new_rows and page_number == 1:
                            print("No data cards found on page. Skipping this URL.")
                            break # Break inner loop, move to next URL
                        
                        if not new_rows:
                            print("No new records found on this page.")
                            break # No more data, break inner loop
                        
                        rows_to_write = []
                        new_records_found_on_page = 0
                        
                        # --- Check for consecutive duplicates ---
                        for row in new_rows:
                            row_tuple = tuple(row)
                            if row_tuple in existing_rows:
                                consecutive_match_count += 1
                            else:
                                consecutive_match_count = 0 # Reset counter
                                existing_rows.add(row_tuple)
                                rows_to_write.append(row)
                                new_records_found_on_page += 1
                            
                            if consecutive_match_count >= CONSECUTIVE_STOP_COUNT:
                                print(f"Found {CONSECUTIVE_STOP_COUNT} consecutive existing rows. Stopping this URL.")
                                stop_scraping_this_url = True
                                break # Break from 'for row in new_rows' loop
                        
                        # --- Write new data if any was found ---
                        if rows_to_write:
                            writer.writerows(rows_to_write)
                            total_records += len(rows_to_write)
                            print(f"Found and saved {len(rows_to_write)} new records.")
                        
                        if new_records_found_on_page == 0 and not stop_scraping_this_url:
                            print("All records on this page were already in the CSV.")

                        # --- Check if we need to stop pagination ---
                        if stop_scraping_this_url:
                            break # Break from 'while True' pagination loop
                        
                        # --- Pagination Click Logic ---
                        try:
                            # Find the "Next" button by its unique aria-label
                            next_button = wait.until(
                                EC.element_to_be_clickable(
                                    (By.CSS_SELECTOR, "button[aria-label='Próximo &raquo;']")
                                )
                            )
                            
                            # Check if the button is disabled (common in pagination)
                            if next_button.get_attribute('disabled'):
                                print("'Next' button is disabled. End of pages for this URL.")
                                break # Break inner loop
                                
                            print("Clicking 'Next' button...")
                            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_button)
                            driver.execute_script("arguments[0].click();", next_button)
                            
                            page_number += 1
                            
                            # Wait for JS to load content
                            # This sleep is important for Livewire/JS frameworks
                            time.sleep(2.0) 

                        except (TimeoutException, NoSuchElementException):
                            print("No 'Next' button found. End of pages for this URL.")
                            break # Break inner loop
                
                except Exception as e:
                    print(f"An error occurred while processing {url}: {e}")
                    # Continue to the next URL in the outer loop
                    continue

    except Exception as e:
        print(f"A major, unrecoverable error occurred: {e}")
    
    finally:
        driver.quit()
        print(f"\n--- Scraping Finished ---")
        print(f"Total {total_records} new records added to {OUTPUT_CSV} during this session.")

# --- Run the Scraper ---
if __name__ == "__main__":
    print("This script will scrape obituary data using Selenium.")
    print("It reads URLs from 'available_pages.csv' and saves data to 'scraped_data.csv'.")
    print("Make sure 'selenium', 'webdriver-manager', and 'beautifulsoup4' are installed.")
    print("pip install selenium webdriver-manager beautifulsoup4\n")
    
    scrape_sites()