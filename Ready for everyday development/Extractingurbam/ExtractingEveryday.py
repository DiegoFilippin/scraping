import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import time
import os
import logging
from urllib.parse import urlsplit
from time import sleep

# Selenium Imports
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
    ElementClickInterceptedException,
)
from webdriver_manager.chrome import ChromeDriverManager

# --- Configuration ---
OBITUARIES_PAGE_URL = "https://www.urbam.com.br/velorios"
PROCESSED_CSV = 'obituaries.csv'

# Stop scraping after this many *consecutive* existing rows are found
CONSECUTIVE_DUPLICATE_STOP = 20

# CSV column order for saving
FINAL_COLUMNS = ['name', 'age', 'date of death', 'UF']
# ---------------------

# Set up basic logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')


# === SECTION 1: Data Loading ===

def load_existing_data(csv_path: str) -> set:
    """
    Loads the existing CSV and returns a set of tuples for fast lookup.
    Handles NaNs by converting them to None.
    """
    if not os.path.exists(csv_path):
        logging.info("No existing CSV found. Will scrape all new data.")
        return set()
    
    try:
        # Read all as strings to avoid type-casting issues, then
        # replace pandas' <NA> or NaN with a simple None.
        df = pd.read_csv(csv_path, dtype=str)
        df = df.where(pd.notna(df), None)
        
        # Create a set of tuples for O(1) lookup
        existing_set = set(df[FINAL_COLUMNS].itertuples(index=False, name=None))
        logging.info(f"Loaded {len(existing_set)} existing records from '{csv_path}'.")
        return existing_set
    except pd.errors.EmptyDataError:
        logging.warning(f"Existing CSV '{csv_path}' is empty. Will start fresh.")
        return set()
    except Exception as e:
        logging.error(f"Error reading existing CSV '{csv_path}': {e}. Treating as empty.")
        return set()


# === SECTION 2: Selenium Scraper Functions (Adapted for Urbam) ===

def wait_for_results_list(driver):
    """Wait for the first result card (div.card) to appear."""
    logging.info("Waiting for results list (div.card.mt-2.mb-2)...")
    return WebDriverWait(driver, 40).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "div.card.mt-2.mb-2"))
    )

def scrape_urbam_results(driver, existing_data_set: set) -> list:
    """
    Extracts entries and stops after finding `CONSECUTIVE_DUPLICATE_STOP`
    consecutive duplicates already in the `existing_data_set`.
    """
    logging.info(f"Scraping the results from the list...")
    
    # Find all card elements
    try:
        cards = driver.find_elements(By.CSS_SELECTOR, "div.card.mt-2.mb-2")
    except Exception as e:
        logging.error(f"Could not find result cards: {e}")
        return []
        
    total_cards_found = len(cards)
    if total_cards_found == 0:
        logging.warning("No result cards found on the page.")
        return []

    logging.info(f"   Found {total_cards_found} total entries. Checking against {len(existing_data_set)} existing records...")

    new_rows = []
    consecutive_duplicates = 0
    log_interval = 25 # Log progress
    
    # Loop over the list
    for idx, card in enumerate(cards, 1):
        name = age = date_of_death = None

        try:
            # 1. Get Name
            # <h3><span class="font-weight-bold text-primary">...</span></h3>
            name_element = card.find_element(By.CSS_SELECTOR, "h3 > span.font-weight-bold.text-primary")
            name = name_element.text.strip()
        except Exception:
            logging.warning(f"Could not find name for item {idx}")

        try:
            # 2. Get Age and Date of Death
            spans = card.find_elements(By.TAG_NAME, "span")
            for i, span in enumerate(spans):
                span_text = span.text.strip()
                
                # <span class="font-weight-bold">Idade:</span>
                # <span class="ml-2">80</span>
                if span_text == "Idade:" and i + 1 < len(spans):
                    age = spans[i+1].text.strip()
                    if not age: age = None # Handle empty string
                    
                # <span class="font-weight-bold ml-2">Data de falecimento:</span>
                # <span class="ml-2">07/11/2025</span>
                if span_text == "Data de falecimento:" and i + 1 < len(spans):
                    date_of_death = spans[i+1].text.strip()
                    if not date_of_death: date_of_death = None # Handle empty string

        except Exception as e:
            logging.warning(f"Error parsing age/date for {name}: {e}")

        if not name:
            logging.warning(f"Skipping item {idx} due to missing name.")
            continue # Skip if we don't even have a name
        
        # --- Duplicate Check Logic ---
        # The tuple must match the structure of the set (name, age, date, UF)
        current_tuple = (name, age, date_of_death, "SP")
        
        if current_tuple in existing_data_set:
            consecutive_duplicates += 1
            if idx % log_interval == 0: # Log progress on duplicates
                 logging.info(f"   ...checked {idx}/{total_cards_found}. (Duplicate #{consecutive_duplicates})")
        else:
            # This is a new row
            consecutive_duplicates = 0 # Reset counter
            row = {"name": name, "age": age, "date of death": date_of_death, "UF": "SP"}
            new_rows.append(row)
            logging.info(f"   Found NEW entry ({idx}): {name}")
            
        # --- Stop Condition Check ---
        if consecutive_duplicates >= CONSECUTIVE_DUPLICATE_STOP:
            logging.info(f"   Hit {CONSECUTIVE_DUPLICATE_STOP} consecutive duplicates. Stopping scrape at item {idx}.")
            break # Exit the for loop
        
        # Print progress at intervals
        if idx % log_interval == 0 or idx == total_cards_found:
            logging.info(f"   ...processed {idx}/{total_cards_found} items. (New: {len(new_rows)})")

    logging.info(f"   Finished extraction. Found {len(new_rows)} new entries.")
    return new_rows

def get_master_obituary_list(existing_data_set: set) -> list:
    """
    Launches a Selenium browser to scrape the master list of all obituaries.
    Passes the existing data set to the scraper function.
    Returns a list of dictionaries (only new items).
    """
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    logging.info("Installing ChromeDriver...")
    service = Service(ChromeDriverManager().install())
    logging.info("Launching Chrome...")

    driver = None
    try:
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => false});")
        logging.info("Chrome launched. Loading page...")

        driver.get(OBITUARIES_PAGE_URL)
        logging.info(f"Page loaded: {driver.title}")

        logging.info("Waiting for name input field...")
        # <input type="text" class="form-control" id="nome" ...>
        nome_input = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.ID, "nome"))
        )

        logging.info("Waiting for search button...")
        # <input type="submit" class="btn btn-primary" value="Pesquisar">
        buscar_btn = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[type="submit"][value="Pesquisar"]'))
        )

        logging.info('Entering " " (space) in name field...')
        nome_input.clear()
        nome_input.send_keys(" ")
        sleep(0.5)

        logging.info("Clicking 'Pesquisar'...")
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", buscar_btn)
            buscar_btn.click()
        except ElementClickInterceptedException:
            logging.warning("Click intercepted. Using JavaScript click...")
            driver.execute_script("arguments[0].click();", buscar_btn)

        # Wait for results
        wait_for_results_list(driver)
        sleep(2)  # Let all items render

        # Scrape, checking against existing data
        new_rows_list = scrape_urbam_results(driver, existing_data_set)
        return new_rows_list

    except TimeoutException as e:
        logging.error(f"TIMEOUT during Selenium scraping: {e}")
        if driver:
            driver.save_screenshot("timeout_urbam_scrape.png")
            logging.error("Screenshot saved: timeout_urbam_scrape.png")
        return [] # Return an empty list on failure
    except WebDriverException as e:
        logging.error(f"CHROME ERROR: {e}")
        return []
    except Exception as e:
        logging.error(f"UNEXPECTED ERROR during Selenium scraping: {e}")
        return []
    finally:
        if driver:
            logging.info("Closing browser...")
            driver.quit()
        logging.info("Selenium part finished.")


# === SECTION 3: Main Execution Logic ===

def main():
    # 1. Load existing data for duplicate checking
    existing_data_set = load_existing_data(PROCESSED_CSV)
    
    # 2. Scrape the master list from the website
    # This list will now *only* contain new items
    scraped_new_rows_list = get_master_obituary_list(existing_data_set)
    
    if not scraped_new_rows_list:
        logging.info("No new obituaries were found to add.")
        return

    logging.info(f"Successfully scraped {len(scraped_new_rows_list)} new obituaries.")
    
    df_new = pd.DataFrame(scraped_new_rows_list)
    df_new = df_new[FINAL_COLUMNS] # Ensure correct column order

    # 3. Load old data for concatenation
    try:
        df_old = pd.read_csv(PROCESSED_CSV)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        df_old = pd.DataFrame(columns=FINAL_COLUMNS)

    # 4. Combine and save
    # Place new items at the top, then append old items
    df_combined = pd.concat([df_new, df_old], ignore_index=True)
    
    # Drop duplicates just in case (e.g., if script was run twice
    # without updating CSV). 'first' keeps the newly scraped one.
    df_combined = df_combined.drop_duplicates(subset=FINAL_COLUMNS, keep='first')
    
    final_count = len(df_combined)
    old_count = len(df_old)
    newly_added_count = final_count - old_count

    # 5. Save to the CSV
    try:
        df_combined.to_csv(PROCESSED_CSV, index=False, encoding='utf-8-sig')
        logging.info(f"\nProcessing complete.")
        logging.info(f"   Added {newly_added_count} new items.")
        logging.info(f"   Total items in '{PROCESSED_CSV}': {final_count}.")
    except Exception as e:
        logging.error(f"\nError saving to CSV: {e}")


if __name__ == "__main__":
    main()