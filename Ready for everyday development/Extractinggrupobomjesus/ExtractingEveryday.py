import time
import re
import pandas as pd
import os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# --- Configuration ---
BASE_URL = "https://grupobomjesus.com/informe-de-falecimento/page/{}/"
CSV_FILENAME = "obituaries.csv"
MAX_PAGES = 200
STOP_THRESHOLD = 20 

# --- Setup CSV and Memory ---
if os.path.exists(CSV_FILENAME):
    df_existing = pd.read_csv(CSV_FILENAME)
    existing_signatures = set(
        df_existing['Name'].astype(str) + "_" + 
        df_existing['Date of Birth'].astype(str) + "_" + 
        df_existing['Date of Death'].astype(str)
    )
else:
    df_existing = pd.DataFrame(columns=['Name', 'Date of Birth', 'Date of Death', 'UF'])
    existing_signatures = set()
    df_existing.to_csv(CSV_FILENAME, index=False)

# --- Regex Patterns ---
dob_pattern = re.compile(r'✰\s*(\d{2}/\d{2}/\d{4})')
dod_pattern = re.compile(r'✞\s*(\d{2}/\d{2}/\d{4})')

# --- Initialize Driver ---
options = webdriver.ChromeOptions()
# options.add_argument("--headless") 
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

consecutive_duplicate_count = 0
new_records = []

try:
    for page_num in range(1, MAX_PAGES + 1):
        # Safety stop check
        if consecutive_duplicate_count >= STOP_THRESHOLD:
            print(f"Reached {STOP_THRESHOLD} consecutive duplicates. Stopping process.")
            break

        url = BASE_URL.format(page_num)
        print(f"--- Scraping Page {page_num} ---")
        driver.get(url)

        # --- Handle Popup (First page only) ---
        if page_num == 1:
            try:
                close_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "button.pum-close.popmake-close"))
                )
                close_btn.click()
                print("Popup closed.")
                time.sleep(1)
            except TimeoutException:
                print("No popup appeared.")

        # --- Find Items ---
        items = driver.find_elements(By.CSS_SELECTOR, "div.gyan-post-grid-item")

        if not items:
            print("No items found on this page. Ending.")
            break

        items_processed_on_page = 0

        for item in items:
            try:
                # --- CRITICAL FIX: Filter out Blog Posts ---
                # We first check if the excerpt exists and contains the death symbols.
                # If not, it's a News/Blog post, so we skip it immediately.
                try:
                    excerpt_element = item.find_element(By.CSS_SELECTOR, "div.gyan-post-list-excerpt")
                    excerpt_text = excerpt_element.text
                except NoSuchElementException:
                    continue # If there is no excerpt, skip entirely

                # If the text doesn't have the star OR the cross, it's not a death notice.
                if '✰' not in excerpt_text and '✞' not in excerpt_text:
                    continue 

                # --- 1. Extract Dates ---
                dob_match = dob_pattern.search(excerpt_text)
                dod_match = dod_pattern.search(excerpt_text)
                dob = dob_match.group(1) if dob_match else "N/A"
                dod = dod_match.group(1) if dod_match else "N/A"

                # --- 2. Extract Name ---
                try:
                    name_element = item.find_element(By.CSS_SELECTOR, "div.gyan-post-title h2 a")
                    raw_name = name_element.text
                    clean_name = " ".join(raw_name.split()) # Remove extra spaces
                except NoSuchElementException:
                    clean_name = "Unknown"

                # --- 3. Logic Check ---
                signature = f"{clean_name}_{dob}_{dod}"

                if signature in existing_signatures:
                    consecutive_duplicate_count += 1
                    # Only print occasional duplicates to reduce clutter
                    if consecutive_duplicate_count % 5 == 0:
                        print(f"Duplicate found: {clean_name} ({consecutive_duplicate_count}/{STOP_THRESHOLD})")
                    
                    if consecutive_duplicate_count >= STOP_THRESHOLD:
                        break 
                else:
                    print(f"Found: {clean_name} | {dob} - {dod}")
                    new_records.append({
                        'Name': clean_name, 
                        'Date of Birth': dob, 
                        'Date of Death': dod,
                        'UF': 'RJ'
                    })
                    existing_signatures.add(signature)
                    consecutive_duplicate_count = 0 # Reset counter
                    items_processed_on_page += 1

            except Exception as e:
                print(f"Error parsing item: {e}")
                continue
        
        print(f"Finished Page {page_num}. Added {items_processed_on_page} new records.")

        # Save progress after every page
        if new_records:
            df_new = pd.DataFrame(new_records)
            df_new.to_csv(CSV_FILENAME, mode='a', header=False, index=False)
            new_records = [] 

finally:
    driver.quit()
    print("Scraping finished.")