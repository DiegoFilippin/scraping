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
PROCESSED_CSV = 'urbam_obituaries.csv'

# Limit Selenium scrape to the first N results
#SCRAPE_LIMIT = 100

# CSV column order for saving
FINAL_COLUMNS = ['name', 'age', 'date of death']
# ---------------------

# Set up basic logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')


# === SECTION 1: Selenium Scraper Functions (Adapted for Urbam) ===

def wait_for_results_list(driver):
    """Wait for the first result card (div.card) to appear."""
    logging.info("Waiting for results list (div.card.mt-2.mb-2)...")
    return WebDriverWait(driver, 40).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "div.card.mt-2.mb-2"))
    )

def scrape_urbam_results(driver) -> list:
    """
    Extracts <li> entries from results list,
    but **ONLY processes the first `SCRAPE_LIMIT` items**.
    """
    logging.info(f"Scraping the results from the list...")
    
    # Find all card elements
    try:
        cards = driver.find_elements(By.CSS_SELECTOR, "div.card.mt-2.mb-2")
    except Exception as e:
        logging.error(f"Could not find result cards: {e}")
        return []
        
    total_cards_found = len(cards)
    
    # Limit to first SCRAPE_LIMIT items
    cards_to_process = cards[:]
    total_cards_to_process = len(cards_to_process)

    logging.info(f"   Found {total_cards_found} total entries. Processing the first {total_cards_to_process}...")

    rows = []
    log_interval = 25 # Log progress
    
    # Loop over the *sliced* list
    for idx, card in enumerate(cards_to_process, 1):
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
            # Find all <span> tags within the card
            spans = card.find_elements(By.TAG_NAME, "span")
            for i, span in enumerate(spans):
                span_text = span.text.strip()
                
                # <span class="font-weight-bold">Idade:</span>
                # <span class="ml-2">80</span>
                if span_text == "Idade:" and i + 1 < len(spans):
                    age = spans[i+1].text.strip()
                    
                # <span class="font-weight-bold ml-2">Data de falecimento:</span>
                # <span class="ml-2">07/11/2025</span>
                if span_text == "Data de falecimento:" and i + 1 < len(spans):
                    date_of_death = spans[i+1].text.strip()

        except Exception as e:
            logging.warning(f"Error parsing age/date for {name}: {e}")

        if name: # Only add if we at least have a name
            row = {"name": name, "age": age, "date of death": date_of_death}
            rows.append(row)
            
        # Print progress at intervals
        if idx % log_interval == 0 or idx == total_cards_to_process:
            logging.info(f"   ...extracted {idx}/{total_cards_to_process} items")

    logging.info(f"   Finished extraction. Found {len(rows)} valid entries from the top {total_cards_to_process}.")
    return rows

def get_master_obituary_list() -> list:
    """
    Launches a Selenium browser to scrape the master list of all obituaries.
    Returns a list of dictionaries.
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

        # Scrape ALL
        all_rows = scrape_urbam_results(driver)
        return all_rows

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


# === SECTION 2: Main Execution Logic (Simplified) ===

def main():
    # 1. Scrape the master list from the website
    # This list will now contain *at most* `SCRAPE_LIMIT` items
    scraped_rows_list = get_master_obituary_list()
    
    if not scraped_rows_list:
        logging.error("Failed to scrape master list. Exiting.")
        return

    logging.info(f"Successfully scraped {len(scraped_rows_list)} obituaries.")
    
    df_new = pd.DataFrame(scraped_rows_list)
    
    # Ensure correct column order
    df_new = df_new[FINAL_COLUMNS]

    # 3. Save to the CSV
    try:
        df_new.to_csv(PROCESSED_CSV, index=False, encoding='utf-8-sig')
        logging.info(f"\nProcessing complete. Successfully saved {len(df_new)} total items to '{PROCESSED_CSV}'.")
    except Exception as e:
        logging.error(f"\nError saving to CSV: {e}")


if __name__ == "__main__":
    main()