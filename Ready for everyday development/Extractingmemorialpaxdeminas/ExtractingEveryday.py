import time
import pandas as pd
import os
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, ElementClickInterceptedException

# --- Configuration ---
URL = "https://www.memorialpaxdeminas.com.br/obituarios"
CSV_FILENAME = "obituaries.csv"
STOP_THRESHOLD = 20  # Stop after finding this many consecutive duplicates

def load_existing_data(filename):
    """Loads existing CSV to check for duplicates."""
    if os.path.exists(filename):
        try:
            return pd.read_csv(filename)
        except pd.errors.EmptyDataError:
            return pd.DataFrame()
    return pd.DataFrame()

def extract_data_from_element(soup_item):
    """Parses a single HTML item to extract specific fields."""
    try:
        # 1. Deceased Name
        name_div = soup_item.find("div", class_="name")
        deceased_name = name_div.find("p").get_text(strip=True) if name_div and name_div.find("p") else None
        
        # 2. Info Section (Dates and Location)
        infos_div = soup_item.find("div", class_="infos")
        
        date_of_birth = None
        date_of_death = None
        city = None
        state_uf = None
        
        if infos_div:
            # Find Date of Birth (Star icon)
            dob_icon = infos_div.find("i", class_="la-star-o")
            if dob_icon and dob_icon.parent:
                date_of_birth = dob_icon.parent.get_text(strip=True)

            # Find Date of Death (Cross icon)
            dod_icon = infos_div.find("i", class_="cruz")
            if dod_icon and dod_icon.parent:
                date_of_death = dod_icon.parent.get_text(strip=True)

            # Find Location (Map icon)
            loc_icon = infos_div.find("i", class_="la-map-marker")
            if loc_icon and loc_icon.parent:
                full_location = loc_icon.parent.get_text(strip=True)
                # Split "Paraopeba - MG"
                if " - " in full_location:
                    parts = full_location.split(" - ")
                    city = parts[0].strip()
                    if len(parts) > 1:
                        state_uf = parts[1].strip()
                else:
                    city = full_location # Fallback if no dash

        return {
            "deceased_name": deceased_name,
            "date_of_birth": date_of_birth,
            "date_of_death": date_of_death,
            "city": city,
            "state_uf": state_uf
        }

    except Exception as e:
        print(f"Error parsing item: {e}")
        return None

def main():
    # 1. Load existing data
    df_existing = load_existing_data(CSV_FILENAME)
    
    # Create a set of unique identifiers (Name + Death Date) for fast checking
    existing_signatures = set()
    if not df_existing.empty:
        # Create a signature string for comparison
        df_existing['signature'] = df_existing['deceased_name'].astype(str) + "_" + df_existing['date_of_death'].astype(str)
        existing_signatures = set(df_existing['signature'].tolist())
        print(f"Loaded {len(df_existing)} existing records.")

    # 2. Setup Selenium
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    # options.add_argument("--headless") # Uncomment to run in background
    
    driver = webdriver.Chrome(options=options)
    
    try:
        driver.get(URL)
        print("Page loaded. Starting scraper...")
        
        # Wait for initial items
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CLASS_NAME, "item_obituario"))
        )

        processed_count = 0
        consecutive_duplicates = 0
        all_scraped_data = []
        
        while True:
            # Get current page source and parse with BeautifulSoup
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            items = soup.find_all("div", class_="item_obituario")
            
            # Only process items we haven't processed yet in this session
            # (Note: In a real browser, DOM grows. We slice to get only new ones if possible, 
            # but to ensure we check duplicates correctly, we check the list from the index we left off)
            new_items_batch = items[processed_count:] 
            
            if not new_items_batch:
                print("No new items found in DOM yet...")
            
            for item in new_items_batch:
                data = extract_data_from_element(item)
                if not data or not data['deceased_name']:
                    continue
                
                # Create signature for check
                signature = f"{data['deceased_name']}_{data['date_of_death']}"
                
                # Logic: Check if this specific record exists in our CSV loaded at start
                if signature in existing_signatures:
                    consecutive_duplicates += 1
                    print(f"Duplicate found: {data['deceased_name']} ({consecutive_duplicates}/20)")
                else:
                    consecutive_duplicates = 0 # Reset if we find a unique one
                    all_scraped_data.append(data)
                    existing_signatures.add(signature) # Add to set to avoid adding same person twice in one run
                    print(f"Scraped: {data['deceased_name']}")

                # Check stop condition immediately inside the loop
                if consecutive_duplicates >= STOP_THRESHOLD:
                    print(f"\nSTOPPING: Found {STOP_THRESHOLD} consecutive duplicates.")
                    break
            
            processed_count = len(items) # Update count for next iteration

            if consecutive_duplicates >= STOP_THRESHOLD:
                break

            # Try to click "Load More"
            try:
                # Find the button
                load_more_btn = driver.find_element(By.CSS_SELECTOR, "a.load_more_obituarios")
                
                # Check if button is visible/interactable
                if "display: none" in load_more_btn.get_attribute("style"):
                    print("No more data to load (Button hidden).")
                    break
                
                # Scroll to button to ensure visibility
                driver.execute_script("arguments[0].scrollIntoView();", load_more_btn)
                time.sleep(1) 
                
                # Click using JavaScript (more robust against overlays)
                driver.execute_script("arguments[0].click();", load_more_btn)
                
                # Wait for the new batch to load (Wait for item count to increase)
                # Simple sleep is often more stable for "Load More" buttons than explicit waits on unknown elements
                time.sleep(2) 
                
            except (NoSuchElementException, TimeoutException):
                print("Load More button not found or timed out. End of list.")
                break
            except ElementClickInterceptedException:
                print("Click intercepted, trying again...")
                time.sleep(2)

    finally:
        driver.quit()

    # 3. Save Data
    print("\n--- Processing Data ---")
    if all_scraped_data:
        new_df = pd.DataFrame(all_scraped_data)
        
        if not df_existing.empty:
            # Remove the temporary 'signature' column from existing df before merging
            if 'signature' in df_existing.columns:
                df_existing = df_existing.drop(columns=['signature'])
            
            # Combine
            final_df = pd.concat([df_existing, new_df], ignore_index=True)
        else:
            final_df = new_df

        # Final Deduplication (Safety net)
        # Drop duplicates based on Name and Death Date to ensure uniqueness
        initial_len = len(final_df)
        final_df.drop_duplicates(subset=['deceased_name', 'date_of_death'], keep='last', inplace=True)
        final_len = len(final_df)
        
        print(f"Total records before final save: {initial_len}")
        print(f"Unique records saved: {final_len}")
        
        final_df.to_csv(CSV_FILENAME, index=False, encoding='utf-8-sig') # utf-8-sig for Excel compatibility
        print(f"Data saved to {CSV_FILENAME}")
    else:
        print("No new unique data found.")

if __name__ == "__main__":
    main()