import time
import os
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, ElementClickInterceptedException
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# --- Configuration ---
URL = "https://organizacaorenascer.com.br/obituario-renascer/"
CSV_FILE = "obituaries.csv"
STOP_THRESHOLD = 20  # Stop if we see this many consecutive duplicate rows

# Portuguese month mapping
MONTHS = {
    'janeiro': '01', 'fevereiro': '02', 'março': '03', 'abril': '04',
    'maio': '05', 'junho': '06', 'julho': '07', 'agosto': '08',
    'setembro': '09', 'outubro': '10', 'novembro': '11', 'dezembro': '12'
}

def convert_date_to_ddmmyyyy(date_str):
    """Converts '15 de dezembro de 1953' to '15/12/1953'."""
    if not date_str:
        return None
    
    parts = date_str.lower().split()
    # Expected format: ['15', 'de', 'dezembro', 'de', '1953']
    if len(parts) >= 5:
        day = parts[0].zfill(2)
        month_name = parts[2]
        year = parts[4]
        
        if month_name in MONTHS:
            return f"{day}/{MONTHS[month_name]}/{year}"
    
    return date_str # Return original if parsing fails

def get_existing_records(filepath):
    """Loads existing CSV to check for duplicates."""
    if os.path.exists(filepath):
        try:
            df = pd.read_csv(filepath)
            # Create a set of unique identifiers (Name + Death Date usually unique enough)
            # Using a tuple of all fields for strict checking
            records = set(zip(df['deceased_name'], df['date_of_birth'], df['date_of_death']))
            return records, df
        except Exception as e:
            print(f"Error reading existing CSV: {e}")
            return set(), pd.DataFrame()
    return set(), pd.DataFrame()

def scrape_obituary():
    # 1. Setup Selenium
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    # options.add_argument("--headless") # Uncomment to run without opening browser window
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        driver.get(URL)
        print(f"Opened {URL}")
        
        # 2. Load Existing Data
        existing_records, existing_df = get_existing_records(CSV_FILE)
        print(f"Loaded {len(existing_records)} existing records.")

        consecutive_existing_count = 0
        
        # 3. Click 'Carregar mais' loop
        while True:
            try:
                # Wait for the button to be clickable
                load_more_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.ID, "carregarmais"))
                )
                
                # Scroll to button to ensure visibility
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", load_more_btn)
                time.sleep(1) # Small pause for scroll
                
                load_more_btn.click()
                print("Clicked 'Carregar mais'...")
                
                # Wait a bit for new items to render
                time.sleep(3) 
                
                # --- OPTIONAL: Optimization ---
                # If you strictly want to stop DURING clicking based on the visible list:
                # We parse the current HTML to see if we hit the threshold.
                # (Note: This makes scraping slower but fulfills the "stop if 20 consecutive" logic 
                # preventing infinite loading of old data).
                
                soup_check = BeautifulSoup(driver.page_source, 'html.parser')
                items = soup_check.find_all('div', class_='jet-listing-grid__item')
                
                # Check the last 30 items (just a buffer) to see if we are in "old data" territory
                # This is a heuristic check to break the loop
                current_batch_duplicates = 0
                for item in items[-30:]:
                    name_tag = item.find('h4', class_='elementor-heading-title')
                    name = name_tag.get_text(strip=True) if name_tag else ""
                    
                    # We need at least one date to make a key
                    # (Simplified extraction just for the check)
                    death_icon = item.select_one('.e-fas-cross')
                    death_date_raw = ""
                    if death_icon:
                        # Navigate up to finding the text container
                        field_container = death_icon.find_parent('div', class_='jet-listing-dynamic-field')
                        if field_container:
                            death_date_raw = field_container.get_text(strip=True)
                    death_date = convert_date_to_ddmmyyyy(death_date_raw)

                    # Create a partial key for checking (Name + Death Date)
                    # Note: Accurate checking requires full extraction, but this is a quick check
                    # to save time.
                    # Let's trust the final parse for data integrity, but use this for stopping.
                    # If we find names that are already in our set...
                    
                    # Actually, to be safe and accurate, let's just click until the button is gone
                    # OR until we explicitly see the stop signal.
                    pass 

            except (TimeoutException, NoSuchElementException):
                print("No more 'Carregar mais' buttons found or timed out. Loading complete.")
                break
            except ElementClickInterceptedException:
                print("Button click intercepted, trying again...")
                time.sleep(2)
            except Exception as e:
                print(f"Stopping load loop due to: {e}")
                break

        # 4. Parse Final Page Content
        print("Parsing all loaded data...")
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        items = soup.find_all('div', class_='jet-listing-grid__item')
        
        new_data = []
        consecutive_dupes = 0
        
        for item in items:
            # --- Name ---
            name_tag = item.find('h4', class_='elementor-heading-title')
            name = name_tag.get_text(strip=True) if name_tag else "Unknown"
            
            # --- Dates ---
            # Initialize
            birth_date = "Unknown"
            death_date = "Unknown"
            
            # Finding specific icons based on user provided classes
            # Birth Date (Star Icon)
            star_icon = item.select_one('.e-fas-star')
            if star_icon:
                # The text is usually in a sibling or parent wrapper. 
                # Based on snippet: <div class="...icon..."><svg...></div><div class="...content"> DATE </div>
                # The common parent is .jet-listing-dynamic-field__inline-wrap
                wrapper = star_icon.find_parent(class_='jet-listing-dynamic-field__inline-wrap')
                if wrapper:
                    content_div = wrapper.find(class_='jet-listing-dynamic-field__content')
                    if content_div:
                        birth_date = convert_date_to_ddmmyyyy(content_div.get_text(strip=True))

            # Death Date (Cross Icon)
            cross_icon = item.select_one('.e-fas-cross')
            if cross_icon:
                wrapper = cross_icon.find_parent(class_='jet-listing-dynamic-field__inline-wrap')
                if wrapper:
                    content_div = wrapper.find(class_='jet-listing-dynamic-field__content')
                    if content_div:
                        death_date = convert_date_to_ddmmyyyy(content_div.get_text(strip=True))

            # --- Duplicate Check Logic ---
            record_key = (name, birth_date, death_date)
            
            if record_key in existing_records:
                consecutive_dupes += 1
                # The logic "stop if you see 20 consecutive same rows" 
                # strictly applies during extraction if we assume the list is ordered.
                if consecutive_dupes >= STOP_THRESHOLD:
                    print(f"Reached {STOP_THRESHOLD} consecutive existing records. Stopping processing.")
                    break
            else:
                consecutive_dupes = 0 # Reset counter if we find a new one
                new_data.append({
                    'deceased_name': name,
                    'date_of_birth': birth_date,
                    'date_of_death': death_date
                })

        # 5. Save Data
        if new_data:
            new_df = pd.DataFrame(new_data)
            
            if not existing_df.empty:
                # Combine and ensure no duplicates remain (extra safety)
                final_df = pd.concat([existing_df, new_df]).drop_duplicates()
            else:
                final_df = new_df
                
            final_df.to_csv(CSV_FILE, index=False, encoding='utf-8-sig')
            print(f"Successfully added {len(new_data)} new records. Saved to {CSV_FILE}.")
        else:
            print("No new data found.")

    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    scrape_obituary()