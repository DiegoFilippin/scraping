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
OBITUARIES_PAGE_URL = "https://planosantacatarina.com.br/novosite/obituarios"
URL_PREFIX = 'https://planosantacatarina.com.br/'
PROCESSED_CSV = 'obituaries.csv'

# Stop condition: Stop processing after finding this many
# consecutive obituaries that are *already* in the CSV.
CONSECUTIVE_MATCH_STOP_COUNT = 20

# *** NEW: Limit Selenium scrape to the first N results ***
SCRAPE_LIMIT = 500

# CSV column order for saving
FINAL_COLUMNS = ['date', 'name', 'link', 'date of birth', 'age', 'UF']
# ---------------------

# Set up basic logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')


# === SECTION 1: Selenium Scraper Functions (from ExtractAll.py) ===

def to_relative_link(href: str) -> str:
    """Converts a full URL to a relative path."""
    if not href:
        return ""
    if href.startswith(("http://", "https://")):
        parts = urlsplit(href)
        path = parts.path.lstrip("/")
        return f"{path}?{parts.query}" if parts.query else path
    return href.lstrip("/")

def wait_for_results_list(driver):
    """Wait for the full results list to appear."""
    logging.info("Waiting for results list (ul.ul)...")
    return WebDriverWait(driver, 40).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "ul.ul"))
    )

def scrape_all_results(driver) -> list:
    """
    Extracts <li> entries from results list,
    but **ONLY processes the first `SCRAPE_LIMIT` items**.
    """
    logging.info("Scraping ALL results from main list...")
    ul = driver.find_element(By.CSS_SELECTOR, "ul.ul")
    lis = ul.find_elements(By.CSS_SELECTOR, "li")
    
    total_lis_found = len(lis)
    
    # --- MODIFICATION: Limit to first SCRAPE_LIMIT items ---
    lis_to_process = lis[:SCRAPE_LIMIT]
    total_lis_to_process = len(lis_to_process)
    # ----------------------------------------------------

    logging.info(f"   Found {total_lis_found} total entries. Processing the first {total_lis_to_process}...")

    rows = []
    # Log progress every 100 items
    log_interval = 100 
    
    # Loop over the *sliced* list
    for idx, li in enumerate(lis_to_process, 1):
        date_text = name_text = link_text = ""

        try:
            date_text = li.find_element(By.TAG_NAME, "strong").text.strip()
        except Exception:
            pass # Silently fail if date is missing

        try:
            a = li.find_element(By.TAG_NAME, "a")
            name_text = a.text.strip()
            href = a.get_attribute("href")
            link_text = to_relative_link(href)
        except Exception:
            pass # Silently fail if name/link is missing

        if date_text or name_text or link_text:
            row = {"date": date_text, "name": name_text, "link": link_text}
            rows.append(row)
            
        # Print progress at intervals
        if idx % log_interval == 0 or idx == total_lis_to_process:
            logging.info(f"   ...extracted {idx}/{total_lis_to_process} items")

    logging.info(f"   Finished extraction. Found {len(rows)} valid entries from the top {total_lis_to_process}.")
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
        nome_input = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.NAME, "nome"))
        )

        logging.info("Waiting for search button...")
        buscar_btn = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[name="enviar"][value="Buscar"]'))
        )

        logging.info('Entering " " (space) in name field...')
        nome_input.clear()
        nome_input.send_keys(" ")
        sleep(0.5)

        logging.info("Clicking 'Buscar'...")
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
        all_rows = scrape_all_results(driver)
        return all_rows

    except TimeoutException as e:
        logging.error(f"TIMEOUT during Selenium scraping: {e}")
        if driver:
            driver.save_screenshot("timeout_full_scrape.png")
            logging.error("Screenshot saved: timeout_full_scrape.png")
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


# === SECTION 2: Detail Scraper Function (from FixingMissingNames.py) ===

def scrape_obituary_details(row_dict: dict) -> tuple:
    """
    Scrapes a single link to find name, date of birth, and age.
    This logic is from FixingMissingNames.py.
    Returns a tuple (name, dob, age).
    """
    link = row_dict['link']
    original_name = row_dict['name']
    
    # Initialize values to return
    found_name = original_name
    found_dob = None
    found_age = None
    
    if not link or pd.isna(link) or not link.strip():
        logging.warning(f"Skipping details for {original_name}: No link provided.")
        return original_name, None, None

    logging.info(f"  Scraping details for: {link}")
    
    # Small delay to be polite
    time.sleep(0.25)
    
    try:
        # Set a user-agent to mimic a browser
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        r = requests.get(link, headers=headers, timeout=10)
        
        if r.status_code != 200:
            logging.error(f"    Error: Failed to fetch {link} (Status code: {r.status_code})")
            return original_name, None, None
            
        soup = BeautifulSoup(r.content, 'html.parser')
        
        # --- 1. Find Name ---
        page_wrapper = soup.find('div', class_='pagewrapper')
        if page_wrapper:
            h4s = page_wrapper.find_all('h4')
            if len(h4s) >= 2:
                name_from_page = ""
                if h4s[1].contents:
                    first_content = h4s[1].contents[0]
                    if isinstance(first_content, str):
                        name_from_page = first_content.strip()

                if (pd.isna(original_name) or not str(original_name).strip()) and name_from_page:
                    found_name = name_from_page
                    logging.info(f"    Found/Fixed name: {found_name}")

        # --- 2. Find Date of Birth ---
        flex_div = soup.find('div', class_='flexdiv')
        if flex_div:
            bblue_spans = flex_div.find_all('span', class_='bblue')
            for span in bblue_spans:
                img_tag = span.find('img', src='dinamicPages/icons/estrela.png')
                if img_tag:
                    span_text = span.get_text(strip=True)
                    date_match = re.search(r'\d{2}/\d{2}/\d{4}', span_text)
                    if date_match:
                        found_dob = date_match.group(0)
                        logging.info(f"    Found DOB: {found_dob}")
                        break 
        
        # --- 3. Find Age ---
        age_label = soup.find('p', class_='labelinformacao', text='Idade')
        if age_label:
            age_content = age_label.find_next_sibling('p', class_='conteudoinformacao')
            if age_content:
                found_age = age_content.get_text(strip=True)
                logging.info(f"    Found Age: {found_age}")

    except requests.RequestException as e:
        logging.error(f"    Error: Request failed for {link}. {e}")
    except Exception as e:
        logging.error(f"    Error: An unexpected error occurred while processing {link}. {e}")
        
    return found_name, found_dob, found_age


# === SECTION 3: Main Execution Logic ===

def main():
    # 1. Load existing data from CSV
    df_existing = pd.DataFrame(columns=FINAL_COLUMNS)
    if os.path.exists(PROCESSED_CSV):
        try:
            df_existing = pd.read_csv(PROCESSED_CSV)
            logging.info(f"Successfully loaded {len(df_existing)} records from {PROCESSED_CSV}.")
        except Exception as e:
            logging.error(f"Error loading {PROCESSED_CSV}: {e}. Starting with an empty list.")
    else:
        logging.warning(f"{PROCESSED_CSV} not found. Will create a new file.")
        
    # Create a set of existing links for fast lookup
    existing_links = set(df_existing['link'].dropna())
    
    
    # 2. Scrape the master list from the website
    # This list will now contain *at most* `SCRAPE_LIMIT` items
    scraped_rows_list = get_master_obituary_list()
    
    if not scraped_rows_list:
        logging.error("Failed to scrape master list. Exiting.")
        return

    
    # 3. Process the list, find new items, and scrape details
    new_obituaries_found = []
    consecutive_matches = 0
    
    logging.info(f"Comparing {len(scraped_rows_list)} scraped items against {len(existing_links)} existing items...")
    
    for row_dict in scraped_rows_list:
        # Fix the link (logic from FixingLinks.py)
        partial_link = row_dict.get('link')
        full_link = ""
        
        if partial_link and not partial_link.startswith(URL_PREFIX) and not partial_link.startswith("http"):
            full_link = URL_PREFIX + partial_link
        elif partial_link:
            full_link = partial_link
        
        row_dict['link'] = full_link # Update dict with the full link
        
        if not full_link:
            logging.warning(f"Skipping item {row_dict.get('name')}: No link found.")
            continue

        # Check if this item is already in our CSV
        if full_link in existing_links:
            consecutive_matches += 1
            # Quieter log for matches, uncomment if you want to see every match
            # logging.info(f"  Match #{consecutive_matches}: '{row_dict.get('name')}' already in CSV.")
            
            # Check stop condition
            if consecutive_matches >= CONSECUTIVE_MATCH_STOP_COUNT:
                logging.info(f"Found {CONSECUTIVE_MATCH_STOP_COUNT} consecutive matches. Stopping search.")
                break
        else:
            # This is a NEW item!
            logging.info(f"*** NEW Item Found: {row_dict.get('name')} ***")
            consecutive_matches = 0  # Reset the counter
            
            # Scrape its details (logic from FixingMissingNames.py)
            name, dob, age = scrape_obituary_details(row_dict)
            
            # Store the complete data
            new_item_data = {
                'date': row_dict.get('date'),
                'name': name, # Use the (potentially fixed) name
                'link': full_link,
                'date of birth': dob,
                'age': age,
                'UF': 'SC'
            }
            new_obituaries_found.append(new_item_data)
            
    # Also log when the loop finishes naturally
    if consecutive_matches < CONSECUTIVE_MATCH_STOP_COUNT:
        logging.info("Finished processing all scraped items.")

    
    # 4. Combine and save the results
    if not new_obituaries_found:
        logging.info("No new obituaries found. File is already up-to-date.")
        return

    logging.info(f"Found and processed {len(new_obituaries_found)} new obituaries.")
    
    df_new = pd.DataFrame(new_obituaries_found)
    
    # Concatenate: new items on top, old items on bottom
    df_combined = pd.concat([df_new, df_existing], ignore_index=True)
    
    # Ensure correct column order
    df_combined = df_combined[FINAL_COLUMNS]

    # Save to the CSV
    try:
        df_combined.to_csv(PROCESSED_CSV, index=False, encoding='utf-8-sig')
        logging.info(f"\nProcessing complete. Successfully saved {len(df_combined)} total items to '{PROCESSED_CSV}'.")
    except Exception as e:
        logging.error(f"\nError saving to CSV: {e}")


if __name__ == "__main__":
    main()