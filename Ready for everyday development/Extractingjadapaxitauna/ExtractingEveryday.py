import time
import re
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# --- Configuration ---
CSV_FILE = 'obituaries.csv'
URL = 'https://www.jadapaxitauna.com.br/'
CONSECUTIVE_THRESHOLD = 20  # Stop after N consecutive duplicates from CSV

def load_existing_data():
    """Loads existing CSV to check for duplicates."""
    try:
        df = pd.read_csv(CSV_FILE)
        # Create a composite key for robust duplicate checking
        df['unique_id'] = df['deceased_name'] + df['date_of_death'] + df['city']
        existing_set = set(df['unique_id'].tolist())
        return df, existing_set, existing_set.copy()  # Return original set twice
    except FileNotFoundError:
        return pd.DataFrame(), set(), set()

def setup_driver():
    """Sets up the Selenium WebDriver."""
    chrome_options = Options()
    chrome_options.add_argument("--headless") # Uncomment to run without opening browser window
    chrome_options.add_argument("--start-maximized")
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver

def parse_date(date_str):
    """Cleans date strings found in the HTML."""
    # Remove extra text or icons representations if picked up by text
    return date_str.strip()

def extract_mother_name(pais_div):
    """Parses the parents div to find the mother's name."""
    if not pais_div:
        return None
    
    # The HTML structure is usually: Father | <br> Mother
    # We get text with a separator to handle the <br>
    text_content = pais_div.get_text(separator='|', strip=True)
    
    parts = text_content.split('|')
    
    # Heuristic: Usually the last part or the part after the pipe is the mother
    if len(parts) > 1:
        return parts[-1].strip()
    return None

def save_progress(existing_df, new_records):
    """Save progress to CSV file."""
    if new_records:
        new_df = pd.DataFrame(new_records)
        
        if not existing_df.empty:
            final_df = pd.concat([existing_df, new_df], ignore_index=True)
        else:
            final_df = new_df
            
        # Final duplicate cleanup just in case
        final_df.drop_duplicates(subset=['deceased_name', 'date_of_death', 'city'], inplace=True)
        
        if 'unique_id' in final_df.columns:
            final_df.drop(columns=['unique_id'], inplace=True)
            
        final_df.to_csv(CSV_FILE, index=False)
        print(f"Progress saved: {len(new_records)} new records added to {CSV_FILE}.")
        return True
    return False

def scrape():
    driver = setup_driver()
    existing_df, existing_ids_from_csv, all_seen_ids = load_existing_data()
    new_records = []
    cities_processed = 0
    save_interval = 10  # Save progress every 10 cities
    
    try:
        driver.get(URL)
        # Wait for the select element to be present
        wait = WebDriverWait(driver, 15)
        select_element = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "select.select_cidade")))
        
        # Extract all city options first
        # Use JS to get options if the element is hidden/Select2
        options_data = driver.execute_script("""
            var select = arguments[0];
            var options = [];
            for (var i = 0; i < select.options.length; i++) {
                var opt = select.options[i];
                options.push({
                    text: opt.textContent,
                    value: opt.value
                });
            }
            return options;
        """, select_element)
        
        city_options = []
        
        for data in options_data:
            val = data["value"]
            text = data["text"].strip()
            
            # Regex to extract City and State from "City Name (UF)"
            match = re.match(r"(.*)\s+\((.*)\)", text)
            if match and val: # Skip placeholder options
                city_name = match.group(1).strip()
                state_uf = match.group(2).strip()
                city_options.append({
                    "text": text,
                    "value": val,
                    "city": city_name,
                    "state": state_uf
                })

        print(f"Found {len(city_options)} cities to scrape.")

        # --- Iterate through Cities ---
        for city_opt in city_options:
            # Skip cities that are not the test city (comment out to scrape all)
            # if city_opt['city'] != TEST_CITY:
            #     continue
            
            print(f"Scraping: {city_opt['city']} - {city_opt['state']}")
            
            # Re-locate element in case DOM refreshed
            try:
                select_element = driver.find_element(By.CSS_SELECTOR, "select.select_cidade")
                
                # Select the city using JS to handle Select2/hidden elements and trigger change
                driver.execute_script("""
                    var select = arguments[0];
                    select.value = arguments[1];
                    select.dispatchEvent(new Event('change'));
                """, select_element, city_opt['value'])
                
                # Wait for the loading overlay to disappear or list to update
                time.sleep(3) # Static wait often safer for these AJAX content swaps
            except Exception as e:
                error_msg = str(e)
                print(f"Error selecting city {city_opt['city']}: {error_msg}")
                
                # If session is invalid, try to recover
                if 'invalid session id' in error_msg.lower():
                    print("Browser session lost. Saving progress and restarting...")
                    save_progress(existing_df, new_records)
                    try:
                        driver.quit()
                    except:
                        pass
                    
                    # Restart driver
                    driver = setup_driver()
                    driver.get(URL)
                    time.sleep(3)
                    
                    # Reload existing data to include what we just saved
                    existing_df, existing_ids_from_csv, all_seen_ids = load_existing_data()
                    new_records = []  # Reset new records since we saved
                    
                    # Try this city again
                    try:
                        select_element = driver.find_element(By.CSS_SELECTOR, "select.select_cidade")
                        driver.execute_script("""
                            var select = arguments[0];
                            select.value = arguments[1];
                            select.dispatchEvent(new Event('change'));
                        """, select_element, city_opt['value'])
                        time.sleep(3)
                    except Exception as retry_error:
                        print(f"Failed to retry city {city_opt['city']}: {retry_error}")
                        continue
                else:
                    continue
            
            consecutive_duplicates = 0
            city_finished = False
            processed_count = 0  # Keep track of how many items we've already processed in this city session
            
            while not city_finished:
                # Get current page content
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                all_obituary_divs = soup.find_all('div', class_='cont_obituario')
                
                # Slice to get only new items
                obituary_divs_to_process = all_obituary_divs[processed_count:]
                
                # Update processed count immediately so next iteration skips these
                processed_count = len(all_obituary_divs)
                
                # If no records found for this city at all
                if not all_obituary_divs:
                    break

                # Process the new batch
                for div in obituary_divs_to_process:
                    # --- Extraction Logic ---
                    
                    # 1. Deceased Name
                    name_tag = div.find('h3')
                    deceased_name = name_tag.get_text(strip=True) if name_tag else "Unknown"
                    
                    # 2. Dates
                    dob = "Unknown"
                    dod = "Unknown"
                    dates_span = div.find('span', class_='datas')
                    if dates_span:
                        # Find birth date (star icon)
                        birth_icon = dates_span.find('i', class_='fa-star')
                        if birth_icon and birth_icon.parent:
                            dob = birth_icon.parent.get_text(strip=True)
                        
                        # Find death date (cross icon)
                        death_icon = dates_span.find('i', class_='icone-cruz')
                        if death_icon and death_icon.parent:
                            dod = death_icon.parent.get_text(strip=True)

                    # 3. Mother's Name
                    pais_div = div.find('div', class_='pais')
                    contact_mother = extract_mother_name(pais_div)

                    # 4. Create Record
                    unique_id = deceased_name + dod + city_opt['city']
                    
                    # --- Stop Condition Logic ---
                    # Check if already in CSV (true duplicate from previous scrape)
                    if unique_id in existing_ids_from_csv:
                        consecutive_duplicates += 1
                        # Skip - already in CSV
                    # Check if we just added it in this session
                    elif unique_id in all_seen_ids:
                        consecutive_duplicates = 0  # Reset counter - this is new data
                        # Skip - already processed in this session
                    else:
                        consecutive_duplicates = 0 # Reset if we find a new one
                        all_seen_ids.add(unique_id) # Add to memory to prevent re-adding in same session
                        
                        record = {
                            'deceased_name': deceased_name,
                            'date_of_birth': dob,
                            'date_of_death': dod,
                            'contact_mother': contact_mother,
                            'city': city_opt['city'],
                            'state_uf': city_opt['state']
                        }
                        new_records.append(record)
                        print(f"Found: {deceased_name}")

                    if consecutive_duplicates >= CONSECUTIVE_THRESHOLD:
                        print(f"Stopping {city_opt['city']}: Found {CONSECUTIVE_THRESHOLD} consecutive existing records.")
                        city_finished = True
                        break
                
                if city_finished:
                    break

                # --- Pagination / Load More ---
                try:
                    # Look for the "Veja +" button
                    load_more_btn = driver.find_element(By.CSS_SELECTOR, "a.click_load")
                    
                    # Check if visible
                    if load_more_btn.is_displayed():
                        print("Loading more records...")
                        driver.execute_script("arguments[0].click();", load_more_btn)
                        time.sleep(3) # Wait for AJAX load
                    else:
                        # Button exists but hidden (end of list)
                        city_finished = True
                except Exception as e:
                    # Button not found (end of list)
                    city_finished = True
            
            # Save progress periodically
            cities_processed += 1
            if cities_processed % save_interval == 0:
                save_progress(existing_df, new_records)
                # Reload to include saved records
                existing_df, existing_ids_from_csv, all_seen_ids = load_existing_data()
                new_records = []

    except Exception as e:
        print(f"An error occurred: {e}")
        # Save whatever we have before exiting
        save_progress(existing_df, new_records)
    
    finally:
        try:
            driver.quit()
        except:
            pass
        
        # --- Save Final Data ---
        if save_progress(existing_df, new_records):
            print("Scraping complete.")
        else:
            print("No new records found in final batch.")

if __name__ == "__main__":
    scrape()
