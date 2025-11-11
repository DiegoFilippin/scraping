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
            
            # Find the container for both dates using a CSS selector
            # This is more robust as it finds elements that *contain* these classes,
            # not an exact match.
            date_container = entry.select_one('div.flex.justify-between') # <--- FIX
            if date_container:
                # Find all spans that *contain* 'font-semibold'
                spans = date_container.find_all('span', class_=lambda c: c and 'font-semibold' in c)
                
                # Based on the HTML, DOB is first, DOD is second
                if len(spans) > 0:
                    date_of_birth = spans[0].get_text(strip=True)
                if len(spans) > 1:
                    date_of_death = spans[1].get_text(strip=True)
            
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
    file_existed = os.path.exists(OUTPUT_CSV)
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
                        
                        if new_rows:
                            writer.writerows(new_rows)
                            total_records += len(new_rows)
                            print(f"Found and saved {len(new_rows)} records.")
                        else:
                            print("No new records found on this page.")
                        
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
        print(f"Total {total_records} new records added to {OUTPUT_CSV}")

# --- Run the Scraper ---
if __name__ == "__main__":
    print("This script will scrape obituary data using Selenium.")
    print("It reads URLs from 'available_pages.csv' and saves data to 'scraped_data.csv'.")
    print("Make sure 'selenium', 'webdriver-manager', and 'beautifulsoup4' are installed.")
    print("pip install selenium webdriver-manager beautifulsoup4\n")
    
    scrape_sites()