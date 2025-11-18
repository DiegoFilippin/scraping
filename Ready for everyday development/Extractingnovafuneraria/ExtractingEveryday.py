import pandas as pd
import re
import time
import os
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup

# --- Configuration ---
URL = "https://www.novafuneraria.com.br/falecimentos/"
OUTPUT_FILE = 'obituaries.csv'
COLUMNS = ['gender', 'name', 'death_date', 'death_time', 'city', 'age', 'marital_status_info', 'deixa', 'birth_date', 'UF']

# --- Setup Logging ---
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[
                        logging.FileHandler("scraper.log"),
                        logging.StreamHandler()
                    ])

# --- Helper Functions ---

def load_existing_data(filename):
    """Loads existing data from the CSV file and removes duplicates."""
    if not os.path.exists(filename):
        logging.info("No existing data file found. Starting fresh.")
        return pd.DataFrame(columns=COLUMNS)
    
    try:
        # --- FIX: Load all columns as strings to prevent type mismatch ---
        df = pd.read_csv(filename, dtype=str) 
        
        # --- Normalize NaN/None to "" ---
        df = df.fillna("") 
        
        df.drop_duplicates(inplace=True)
        # --- END FIX ---
        logging.info(f"Loaded {len(df)} existing unique records from {filename}.")
        return df
    except pd.errors.EmptyDataError:
        logging.warning(f"{filename} is empty. Starting fresh.")
        return pd.DataFrame(columns=COLUMNS)
    except Exception as e:
        logging.error(f"Error loading {filename}: {e}. Starting fresh.")
        return pd.DataFrame(columns=COLUMNS)

def init_driver():
    """Initializes the Selenium WebDriver."""
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    driver = webdriver.Chrome(options=options)
    return driver

def parse_name_gender(text):
    """Parses name and gender from the 'A Senhora' / 'O Senhor' line."""
    gender = None
    name = None
    
    # Check for both "A Senhora" and "O Senhor"
    if 'A Senhora:' in text:
        gender = 'F'
        name = text.split('A Senhora:', 1)[-1].strip()
    elif 'O Senhor:' in text:
        gender = 'M'
        name = text.split('O Senhor:', 1)[-1].strip()
    elif 'O jovem:' in text:
        gender = 'M'
        name = text.split('O jovem:', 1)[-1].strip()
    elif 'A Jovem:' in text:
        gender = 'F'
        name = text.split('A Jovem:', 1)[-1].strip()
    elif 'O menor:' in text:
        gender = 'M'
        name = text.split('O menor:', 1)[-1].strip()
    elif 'A menor:' in text:
        gender = 'F'
        name = text.split('A menor:', 1)[-1].strip()
    else:
        # Handle cases without title, e.g., "Dafiny Souza Daparé Elias"
        # This is a fallback and might be less accurate
        name = text.strip()

    # Clean up name if it was combined with other text (single p use case)
    if name:
        # Stop at "Faleceu" or "Deixa"
        name = re.split(r'Faleceu|Deixa', name, 1)[0].strip()

    return gender, name

def parse_death_details(text):
    """Parses date, time, city, and age from the 'Faleceu' line."""
    death_date = None
    death_time = None
    city = None
    age = None

    # Regex to find date (dd/mm/yy) and time (hh:mm)
    date_match = re.search(r'(\d{1,2}/\d{1,2}/\d{2,4})', text)
    time_match = re.search(r'às (\d{1,2}:\d{1,2})', text)
    
    if date_match:
        # Fix year format from 'yy' to '20yy'
        date_parts = date_match.group(1).split('/')
        if len(date_parts[2]) == 2:
            date_parts[2] = '20' + date_parts[2]
        death_date = '/'.join(date_parts)

    if time_match:
        death_time = time_match.group(1)

    # Regex for city: "em [CityName] com"
    city_match = re.search(r'em ([\w\s\-\.]+) com', text)
    if city_match:
        city = city_match.group(1).strip()

    # Regex for age: "com [Age] anos" or "com [Age] meses"
    age_match = re.search(r'com (\d+) (anos|meses) de idade', text)
    if age_match:
        age_str = age_match.group(1)
        age_unit = age_match.group(2)
        if age_unit == 'anos':
            age = int(age_str)
        else:
            age = f"{age_str} meses" # Keep "meses" for clarity

    return death_date, death_time, city, age

def parse_family_details(text_block):
    """Parses marital status and family ('deixa') info."""
    marital_status = None
    deixa_info = None

    # Remove burial info first to avoid confusion
    text_block = re.sub(r'O sepultamento.*|O velório.*|Seu corpo.*', '', text_block, flags=re.IGNORECASE)

    # Find marital status (starts with 'Era' or 'Deixa viúvo/a')
    marital_match = re.search(r'^(Era [^\.]+)\.', text_block.strip())
    if marital_match:
        marital_status = marital_match.group(1).strip()
    
    # Find 'deixa' info
    deixa_match = re.search(r'deixa (.*)', text_block, flags=re.IGNORECASE)
    if deixa_match:
        deixa_info = deixa_match.group(1).strip()
        # Clean up: remove the marital status if it was captured
        if marital_status:
            deixa_info = deixa_info.replace(marital_status, '').strip()
            # Handle cases like "e deixa..."
            if deixa_info.lower().startswith('e'):
                deixa_info = deixa_info[1:].strip()
        
        # Clean up trailing text
        deixa_info = deixa_info.split('.')[0].strip()

    # Handle cases where "Era..." is missing but "Deixa viúvo/a" is present
    if not marital_status:
        viuvo_match = re.search(r'^(Deixa viúv[oa] [^\.]+)\.', text_block.strip())
        if viuvo_match:
            marital_status = viuvo_match.group(1).strip()
            # Clean 'deixa' if it was captured here
            if deixa_info and marital_status in deixa_info:
                 deixa_info = deixa_info.replace(marital_status, '').strip()
                 if deixa_info.lower().startswith('e'):
                    deixa_info = deixa_info[1:].strip()

    return marital_status, deixa_info

def parse_birth_date(text):
    """Parses the birth date."""
    # Handle variations: "nascimento:", "nascimento;", "nascimento?"
    birth_date_match = re.search(r'Data de nascimento[:;?]?\s*([\d/]+)', text, flags=re.IGNORECASE)
    if birth_date_match:
        return birth_date_match.group(1).strip().split('.')[0] # Clean trailing dots
    return None

def main():
    driver = init_driver()
    new_records = []
    
    df_existing = load_existing_data(OUTPUT_FILE)
    len_existing = len(df_existing) # Store count of *clean* existing data

    try:
        logging.info(f"Navigating to {URL}")
        driver.get(URL)
        
        # Click the cookie button
        try:
            cookie_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CLASS_NAME, 'cmplz-accept'))
            )
            cookie_button.click()
            logging.info("Clicked 'Aceitar' cookie button.")
            time.sleep(2) # Wait for overlay to disappear
        except TimeoutException:
            logging.warning("Cookie button not found or not clickable.")
        except Exception as e:
            logging.error(f"Error clicking cookie button: {e}")

        # --- Parse Page Content ---
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Find ALL p tags in ALL main content areas
        content_areas = soup.find_all('div', class_='wpb_text_column')
        if not content_areas:
            logging.error("Could not find main content areas. Aborting.")
            return

        all_paragraphs = []
        for area in content_areas:
            all_paragraphs.extend(area.find_all('p'))

        logging.info(f"Found {len(content_areas)} content areas, totaling {len(all_paragraphs)} <p> tags.")

        i = 0
        while i < len(all_paragraphs):
            p_text = all_paragraphs[i].get_text(strip=True)
            
            # Check for the record separator
            if '-.-.–.-' in p_text or '.-.-.-.-' in p_text:
                record_paragraphs_texts = []
                j = i + 1 # Start from the next paragraph

                # Collect all paragraphs until the next separator
                while j < len(all_paragraphs):
                    current_p_text = all_paragraphs[j].get_text(strip=True)
                    
                    # UPDATED: Use flexible 'in' check
                    if '-.-.–.-' in current_p_text or '.-.-.-.-' in current_p_text:
                        break # Found next separator

                    if current_p_text: # Avoid empty paragraphs
                        record_paragraphs_texts.append(current_p_text)
                    j += 1
                
                i = j # Move main index to the next separator
                
                if record_paragraphs_texts:
                    # --- NEW LOGIC: Combine all text first ---
                    combined_info = " ".join(record_paragraphs_texts)
                    
                    # Initialize record with Nones
                    record = {col: None for col in COLUMNS}
                    
                    # 1. Parse Name and Gender (always from first part)
                    record['gender'], record['name'] = parse_name_gender(record_paragraphs_texts[0])

                    # 2. Parse Birth Date (always from last part)
                    record['birth_date'] = parse_birth_date(combined_info)
                    
                    # --- NEW LOGIC: Handle single-paragraph records ---
                    if len(record_paragraphs_texts) == 1:
                        # If it's a single paragraph, the name, death, family, and birthdate
                        # are all in `combined_info`. We need to re-parse the name.
                        
                        temp_text = combined_info
                        
                        # Remove birthdate text if found
                        if record['birth_date']:
                            temp_text = re.sub(r'Data de nascimento[:;?]?\s*([\d/]+)\.?$', '', temp_text, flags=re.IGNORECASE).strip()

                        # Re-parse gender and name
                        record['gender'], record['name'] = parse_name_gender(temp_text)
                        
                        # Remove name from temp_text to isolate death/family info
                        if record['name']:
                             # Find the name and get text *after* it
                            name_match = re.search(re.escape(record['name']), temp_text)
                            if name_match:
                                temp_text = temp_text[name_match.end():].strip()

                        # Now parse death and family from the remaining text
                        record['death_date'], record['death_time'], record['city'], record['age'] = parse_death_details(temp_text)
                        record['marital_status_info'], record['deixa'] = parse_family_details(temp_text)

                    else:
                        # --- ORIGINAL LOGIC for multi-paragraph records ---
                        # 3. Parse Death Details (usually 2nd paragraph)
                        death_text = ""
                        if len(record_paragraphs_texts) > 1:
                            death_text = record_paragraphs_texts[1]
                        record['death_date'], record['death_time'], record['city'], record['age'] = parse_death_details(death_text)

                        # 4. Parse Family Details (usually 3rd paragraph, but we check combined text)
                        record['marital_status_info'], record['deixa'] = parse_family_details(combined_info)

                    # --- Add to new records list ---
                    record['UF'] = 'SP'  # Add state
                    new_records.append(record)
                
            else:
                i += 1 # Not a separator, move to next paragraph

    except Exception as e:
        logging.error(f"An error occurred during scraping: {e}")
    finally:
        driver.quit()
        logging.info("WebDriver closed.")

    if not new_records:
        logging.info("No new records found on the page.")
        return

    logging.info(f"Found {len(new_records)} new potential records.")
    
    # --- Data Processing and Saving ---
    df_new = pd.DataFrame(new_records)
    
    # Drop rows where name is missing (likely parsing errors)
    df_new = df_new.dropna(subset=['name'])

    if df_new.empty:
        logging.info("No valid new records found after parsing.")
        return

    # --- FIX: Convert all new data to string AND fill Nones/NaNs with "" ---
    # This makes it identical in type to the loaded data (which is loaded as str)
    df_new = df_new.astype(str)
    df_new.replace('None', '', inplace=True) # astype(str) converts Python's None to the string 'None'
    df_new.replace('nan', '', inplace=True)  # astype(str) converts np.nan to the string 'nan'
    df_new = df_new.fillna("") # Catch any other Nones just in case
    # --- END FIX ---

    # Append ALL new records to the existing dataframe
    df_combined = pd.concat([df_existing, df_new], ignore_index=True)
    
    # Get count before dropping duplicates
    total_records_before_dedup = len(df_combined)
    
    # Final drop of duplicates, as requested
    df_combined.drop_duplicates(inplace=True)
    
    # Get count after dropping duplicates
    total_records_after_dedup = len(df_combined)
    
    new_records_added = total_records_after_dedup - len_existing # Use stored clean count

    try:
        df_combined.to_csv(OUTPUT_FILE, index=False, encoding='utf-8-sig')
        logging.info(f"Successfully saved {total_records_after_dedup} total unique records to {OUTPUT_FILE}.")
        if new_records_added > 0:
            logging.info(f"Added {new_records_added} new unique records.")
        else:
            logging.info("No new unique records were added.")
        logging.info(f"Removed {total_records_before_dedup - total_records_after_dedup} duplicate records.")
    except Exception as e:
        logging.error(f"Failed to save data to {OUTPUT_FILE}: {e}")

if __name__ == "__main__":
    main()