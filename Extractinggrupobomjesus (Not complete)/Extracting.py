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
CSV_FILENAME = "falecimentos.csv"
MAX_PAGES = 200
STOP_THRESHOLD = 20  # Stop if we see this many duplicates in a row

# --- Setup CSV and Memory ---
# We load existing data to check for duplicates
if os.path.exists(CSV_FILENAME):
    df_existing = pd.read_csv(CSV_FILENAME)
    # Create a set of unique identifiers (Name + DOB + DOD) to check against fast
    # We convert to string to ensure comparison works strictly
    existing_signatures = set(
        df_existing['Name'].astype(str) + "_" + 
        df_existing['Date of Birth'].astype(str) + "_" + 
        df_existing['Date of Death'].astype(str)
    )
else:
    df_existing = pd.DataFrame(columns=['Name', 'Date of Birth', 'Date of Death'])
    existing_signatures = set()
    # Create file with headers if it doesn't exist
    df_existing.to_csv(CSV_FILENAME, index=False)

# --- Regex Patterns ---
# Looks for date format DD/MM/YYYY after the specific symbols
dob_pattern = re.compile(r'✰\s*(\d{2}/\d{2}/\d{4})')
dod_pattern = re.compile(r'✞\s*(\d{2}/\d{2}/\d{4})')

# --- Initialize Driver ---
options = webdriver.ChromeOptions()
# options.add_argument("--headless") # Uncomment to run without opening the browser window
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

consecutive_duplicate_count = 0
new_records = []

try:
    for page_num in range(1, MAX_PAGES + 1):
        if consecutive_duplicate_count >= STOP_THRESHOLD:
            print(f"Reached {STOP_THRESHOLD} consecutive duplicates. Stopping process.")
            break

        # Construct URL (Page 1 is usually just the base URL, but /page/1/ often works too)
        url = BASE_URL.format(page_num)
        print(f"Scraping Page {page_num}...")
        driver.get(url)

        # --- Handle Popup (Only likely on first page load) ---
        if page_num == 1:
            try:
                # Wait up to 5 seconds for the popup close button
                close_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "button.pum-close.popmake-close"))
                )
                close_btn.click()
                print("Popup closed.")
                time.sleep(1) # Brief pause for animation
            except TimeoutException:
                print("No popup appeared or verified.")

        # --- Find Items ---
        # Find all the grid items containing the info
        items = driver.find_elements(By.CSS_SELECTOR, "div.gyan-post-grid-item")

        if not items:
            print("No items found on this page. Ending.")
            break

        page_has_new_data = False

        for item in items:
            try:
                # 1. Extract Name
                try:
                    name_element = item.find_element(By.CSS_SELECTOR, "div.gyan-post-title h2 a")
                    raw_name = name_element.text
                    # Clean whitespace (remove the trailing tabs/spaces mentioned in prompt)
                    clean_name = " ".join(raw_name.split())
                except NoSuchElementException:
                    clean_name = "Unknown"

                # 2. Extract Dates (DOB and DOD)
                try:
                    excerpt_element = item.find_element(By.CSS_SELECTOR, "div.gyan-post-list-excerpt")
                    excerpt_text = excerpt_element.text
                    
                    # Regex Search
                    dob_match = dob_pattern.search(excerpt_text)
                    dod_match = dod_pattern.search(excerpt_text)

                    dob = dob_match.group(1) if dob_match else "N/A"
                    dod = dod_match.group(1) if dod_match else "N/A"
                except NoSuchElementException:
                    dob = "N/A"
                    dod = "N/A"

                # 3. Logic Check
                signature = f"{clean_name}_{dob}_{dod}"

                if signature in existing_signatures:
                    consecutive_duplicate_count += 1
                    print(f"Duplicate found: {clean_name} ({consecutive_duplicate_count}/{STOP_THRESHOLD})")
                    
                    if consecutive_duplicate_count >= STOP_THRESHOLD:
                        break # Break item loop, which triggers main loop break
                else:
                    # It's new!
                    print(f"New Record: {clean_name} | {dob} - {dod}")
                    new_records.append({
                        'Name': clean_name, 
                        'Date of Birth': dob, 
                        'Date of Death': dod
                    })
                    existing_signatures.add(signature) # Add to memory so we don't add it twice in this run
                    consecutive_duplicate_count = 0 # Reset counter because we found a new one
                    page_has_new_data = True

            except Exception as e:
                print(f"Error parsing item: {e}")
                continue
        
        # Save progress after every page (Safety measure)
        if new_records:
            df_new = pd.DataFrame(new_records)
            # Append to CSV without writing header
            df_new.to_csv(CSV_FILENAME, mode='a', header=False, index=False)
            new_records = [] # Clear memory buffer

finally:
    driver.quit()
    print("Scraping finished.")