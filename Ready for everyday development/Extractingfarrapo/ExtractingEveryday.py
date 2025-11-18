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

# --- Helper Function (Copied from previous version) ---

def get_data_by_label(entry, label_text):
    """
    Finds a label (e.g., 'Filiação:') and extracts text from the next sibling <div>.
    Handles special case for 'Filhos:' which may contain multiple <p> tags.
    """
    try:
        # Find the label tag. We use a lambda to find the text flexibly.
        label_tag = entry.find('div', string=lambda t: t and label_text in t.strip())
        if not label_tag:
            return 'N/A'
        
        data_tag = label_tag.find_next_sibling('div')
        if not data_tag:
            return 'N/A'
        
        # Special handling for 'Filhos:' or other fields with <p> tags
        p_tags = data_tag.find_all('p')
        if p_tags:
            # Get text from all <p> tags, strip whitespace, and replace non-breaking spaces
            text_parts = [p.get_text(strip=True).replace('\xa0', ' ') for p in p_tags]
            # Join all non-empty text parts with a space
            full_text = ' '.join(filter(None, text_parts))
            return full_text
        
        # Default case for single-line data
        return data_tag.get_text(strip=True).replace('\xa0', ' ')
    except Exception as e:
        print(f"Error parsing label {label_text}: {e}")
        return 'N/A'

# --- Main Scraper Function (Re-written for Selenium) ---

def scrape_obituaries():
    """
    Main function to scrape obituaries from farrapo.com.br using Selenium
    to handle dynamic page navigation.
    """
    url = "https://farrapo.com.br/obituario.html#lista"
    output_filename = 'obituaries.csv'
    headers = ['name', 'date_of_death', 'date_of_birth', 'age', 'filiacao', 'conjuge', 'filhos', 'UF']
    CONSECUTIVE_STOP_COUNT = 20
    
    # --- Setup Selenium ---
    print("Setting up Selenium WebDriver...")
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument('--disable-logging')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])
    
    try:
        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
    except Exception as e:
        print(f"Error setting up WebDriver: {e}")
        print("Please ensure Chrome is installed.")
        return

    wait_long = WebDriverWait(driver, 20) # 20 second wait
    
    # --- Load existing data ---
    file_existed = os.path.exists(output_filename)
    existing_rows = set()
    if file_existed:
        print(f"Loading existing data from {output_filename}...")
        try:
            with open(output_filename, 'r', newline='', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader) # Skip header
                for row in reader:
                    # Only add the first 7 columns to match the comparison tuple later
                    existing_rows.add(tuple(row[:7]))
            print(f"Loaded {len(existing_rows)} existing unique entries.")
        except Exception as e:
            print(f"Error reading {output_filename}: {e}. Starting fresh.")
            file_existed = False
    else:
        print(f"No existing {output_filename} found. Will create a new one.")

    consecutive_match_count = 0
    page_number = 1
    stop_scraping = False

    print(f"Starting scrape. Data will be saved to {output_filename}")

    try:
        driver.get(url)
        print("Waiting for initial page content to load...")
        # Wait for the main list container to be visible
        # FIX: Wait for the *first entry* to be present, not the 'lista' ID,
        # which is an empty anchor and may not be considered "visible".
        # We'll wait for presence_of_element_located, as that's all we need.
        wait_long.until(EC.presence_of_element_located((By.CLASS_NAME, "border-bottom")))
        print("Page loaded.")

        # Open in 'append' mode ('a')
        with open(output_filename, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write headers only if the file did not exist at the start
            if not file_existed:
                writer.writerow(headers)

            while not stop_scraping:
                print(f"--- Scraping Page {page_number} ---")
                
                # Wait for the entries to be present on the page
                try:
                    wait_long.until(EC.presence_of_element_located((By.CLASS_NAME, "border-bottom")))
                except TimeoutException:
                    print("No entries found on page. Stopping.")
                    break
                
                # Give JS a moment to render everything
                time.sleep(1.0) 
                
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                
                # Find all obituary entries on the page
                entries = soup.find_all('div', class_='row p-0 m-0 border-bottom mb-2 mt-2')

                if not entries and page_number == 1:
                    print("No records found on the first page. Stopping.")
                    break
                
                if not entries and page_number > 1:
                     print("No more entries found after click. This is likely the end.")
                     break
                
                new_records_found_on_page = 0
                
                # --- Parsing Loop (from our old script) ---
                for entry in entries:
                    try:
                        # --- Extract Name ---
                        name_tag = entry.select_one('div.text-danger.h3.font-weight-bold')
                        name = name_tag.get_text(strip=True) if name_tag else 'N/A'
                        
                        # --- Extract Date of Death ---
                        dod_tag = entry.select_one('div.h6.p-0')
                        dod_text = dod_tag.get_text(strip=True) if dod_tag else ''
                        dod_match = re.search(r'(\d{2}/\d{2}/\d{4})', dod_text)
                        date_of_death = dod_match.group(1) if dod_match else 'N/A'
                        
                        # --- Extract Date of Birth & Age ---
                        dob_age_tag = entry.find('div', string=lambda t: t and 'Nascimento:' in t.strip())
                        date_of_birth = 'N/A'
                        age = 'N/A'
                        if dob_age_tag:
                            dob_age_data_tag = dob_age_tag.find_next_sibling('div')
                            if dob_age_data_tag:
                                dob_age_text = dob_age_data_tag.get_text(strip=True).replace('\xa0', ' ')
                                date_of_birth = dob_age_text.split('(')[0].strip()
                                if not date_of_birth:
                                    date_of_birth = 'N/A'
                                age_match = re.search(r'\((\d+)\s+anos\)', dob_age_text)
                                age = age_match.group(1) if age_match else 'N/A'
                                
                        # --- Extract Other Fields using Helper ---
                        filiacao = get_data_by_label(entry, 'Filiação:')
                        conjuge = get_data_by_label(entry, 'Cônjuge:')
                        filhos = get_data_by_label(entry, 'Filhos:')
                        
                        # --- Check against existing data ---
                        scraped_row_list = [name, date_of_death, date_of_birth, age, filiacao, conjuge, filhos, 'RS']
                        scraped_row_tuple = tuple(scraped_row_list[:7])  # Exclude UF from comparison
                        
                        if scraped_row_tuple in existing_rows:
                            consecutive_match_count += 1
                        else:
                            writer.writerow(scraped_row_list)
                            existing_rows.add(scraped_row_tuple)
                            consecutive_match_count = 0 # Reset counter
                            new_records_found_on_page += 1
                        
                        if consecutive_match_count >= CONSECUTIVE_STOP_COUNT:
                            print(f"\nFound {CONSECUTIVE_STOP_COUNT} consecutive existing rows. Stopping scrape.")
                            stop_scraping = True
                            break # Break from 'entries' loop
                    
                    except Exception as e:
                        print(f"Error parsing an entry: {e}")

                # --- End of 'entries' loop ---
                
                if stop_scraping:
                    break # Break from 'while' loop
                
                if new_records_found_on_page > 0:
                    print(f"Wrote {new_records_found_on_page} new records from page {page_number}.")
                else:
                    print(f"All records on page {page_number} were already in the CSV.")
                
                # --- Pagination Logic ---
                try:
                    # Find the first record on the *current* page to check for staleness
                    first_record_element = driver.find_element(By.CLASS_NAME, "border-bottom")

                    print("Looking for 'Next' button...")
                    # Find the "Próxima" button
                    next_button = driver.find_element(By.XPATH, "//div[contains(@class, 'btn-card') and contains(text(), 'Próxima')]")
                    
                    print("Clicking 'Next' button...")
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_button)
                    time.sleep(0.5) # Brief pause
                    driver.execute_script("arguments[0].click();", next_button)
                    
                    # Wait for the first record to go stale (i.e., page has refreshed)
                    print("Waiting for page content to refresh...")
                    wait_long.until(EC.staleness_of(first_record_element))
                    
                    page_number += 1

                except (TimeoutException, NoSuchElementException):
                    print("No 'Next' button found or it failed to load. Scraping complete.")
                    break # Break 'while' loop
    
    except Exception as e:
        print(f"A major error occurred: {e}")
    
    finally:
        driver.quit()
        print(f"\nScraping finished. Total {len(existing_rows)} unique records saved to {output_filename}")

# --- Run the Scraper ---
if __name__ == "__main__":
    print("This script will scrape obituary data from farrapo.com.br using Selenium.")
    print("It requires the 'selenium', 'webdriver-manager', and 'beautifulsoup4' libraries.")
    print("You can install them by running:")
    print("pip install selenium webdriver-manager beautifulsoup4\n")
    
    scrape_obituaries()