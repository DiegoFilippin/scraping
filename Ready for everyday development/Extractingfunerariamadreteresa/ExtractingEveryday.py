import time
import re
import os
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# --- CONFIGURATION ---
CSV_FILENAME = 'obituaries.csv'
URL = "https://funerariamadreteresa.com.br/falecimentos"

def load_existing_data():
    """Loads existing CSV to check for duplicates based on a signature."""
    if not os.path.exists(CSV_FILENAME):
        return set(), []
    try:
        df = pd.read_csv(CSV_FILENAME)
        # Create unique signature: Name + DOB + DOD
        signatures = set(
            (str(row['Name']) + str(row['Date_of_Birth']) + str(row['Date_of_Death'])).strip()
            for index, row in df.iterrows()
        )
        return signatures, df.to_dict('records')
    except Exception as e:
        print(f"Error loading CSV: {e}")
        return set(), []

def parse_family_text(text):
    """
    Parses family text and maps messy keys to standardized columns.
    """
    # 1. Define standard buckets
    standardized_data = {
        "Cônjuge": [],
        "Pais": [],
        "Filhos": [],
        "Genros_Noras": [],
        "Netos": [],
        "Bisnetos": [],
        "Irmãos": [],
        "Outros_Familiares": []
    }
    other_details_text = []
    
    if not text:
        return {}, ""

    # 2. Split text by commas
    parts = text.split(',')
    
    for part in parts:
        part = part.strip()
        
        if ':' in part:
            subparts = part.split(':', 1)
            raw_key = subparts[0].strip()
            value = subparts[1].strip()
            
            k_lower = raw_key.lower()
            
            # Skip long sentences mistakenly parsed as keys (e.g. "comunicam o falecimento...")
            if len(raw_key) > 35 or "falecimento" in k_lower:
                other_details_text.append(f"{raw_key}: {value}")
                continue

            # --- MAPPING LOGIC ---
            if any(x in k_lower for x in ['espos', 'companheir', 'viuv', 'conjuge']):
                standardized_data["Cônjuge"].append(value)
                
            elif any(x in k_lower for x in ['pai', 'mãe', 'mâe', 'padrasto', 'madrasta', 'criação']):
                standardized_data["Pais"].append(value)
                
            elif any(x in k_lower for x in ['filho', 'filha', 'entead']):
                standardized_data["Filhos"].append(value)
                
            elif any(x in k_lower for x in ['genro', 'nora']):
                standardized_data["Genros_Noras"].append(value)
                
            elif 'bisnet' in k_lower: 
                standardized_data["Bisnetos"].append(value)
                
            elif 'net' in k_lower:
                standardized_data["Netos"].append(value)
                
            elif 'irm' in k_lower: # Irmão, Irmã, Irmãos
                standardized_data["Irmãos"].append(value)
                
            else:
                # Cunhados, Sobrinhos, Primos, or weird keys go here
                standardized_data["Outros_Familiares"].append(f"{raw_key}: {value}")

        else:
            other_details_text.append(part)

    # 3. Convert lists to single strings (e.g., "João; Maria")
    final_record = {}
    for key, val_list in standardized_data.items():
        if val_list:
            final_record[key] = "; ".join(val_list)
            
    return final_record, ", ".join(other_details_text)

def main():
    existing_signatures, existing_data = load_existing_data()
    new_data = []
    consecutive_duplicates = 0
    stop_limit = 20

    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 15) 

    try:
        driver.get(URL)
        print("Page loaded.")

        # Search
        wait.until(EC.presence_of_element_located((By.ID, "wa_falecimentos_nome"))).send_keys(" ")
        search_btn = driver.find_element(By.XPATH, "//button[contains(@onclick, 'wa_falecimentos')]")
        driver.execute_script("arguments[0].click();", search_btn)
        print("Search triggered...")

        time.sleep(3)
        wait.until(EC.presence_of_element_located((By.ID, "wa_ultimos_falecimentos")))

        ul_element = driver.find_element(By.ID, "wa_ultimos_falecimentos")
        li_elements = ul_element.find_elements(By.TAG_NAME, "li")
        total_items = len(li_elements)
        print(f"Found {total_items} records to process.")

        for i in range(total_items):
            if consecutive_duplicates >= stop_limit:
                print(f"Reached limit of {stop_limit} duplicates. Stopping.")
                break

            try:
                # Aggressive Cleanup of previous modals
                driver.execute_script("document.querySelectorAll('.modal-backdrop').forEach(el => el.remove());")
                driver.execute_script("document.body.classList.remove('modal-open');")

                # Re-locate list item
                ul = driver.find_element(By.ID, "wa_ultimos_falecimentos")
                li = ul.find_elements(By.TAG_NAME, "li")[i]
                if not li.is_displayed(): continue

                # 1. Extract Basic Info
                try:
                    date_text = li.find_element(By.CLASS_NAME, "wa_data_falecimento").text.strip()
                    dates = re.findall(r'\d{2}/\d{2}/\d{4}', date_text)
                    dob = dates[0] if len(dates) > 0 else ""
                    dod = dates[1] if len(dates) > 1 else ""

                    name_tag = li.find_element(By.CLASS_NAME, "wa_nome_falecimento").find_element(By.TAG_NAME, "a")
                    name = name_tag.text.strip()
                    onclick_attr = name_tag.get_attribute("onclick")
                except NoSuchElementException:
                    continue 

                if not name: continue

                # Check Duplicate
                signature = (name + dob + dod).strip()
                if signature in existing_signatures:
                    print(f"Skipping existing: {name}")
                    consecutive_duplicates += 1
                    continue
                else:
                    consecutive_duplicates = 0

                print(f"Scraping new: {name}")

                # 2. Open Modal via JS
                driver.execute_script(onclick_attr)

                # 3. Wait for Family Info
                # Scoped to #ModalFalecimento to avoid finding hidden/old popups
                # Using 'presence' instead of 'visibility' to avoid timeout on fade-in
                try:
                    modal_family_div = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#ModalFalecimento div[class^='dados_convite']")))
                    # Use JS to force get text even if browser thinks it's not fully visible
                    family_text = driver.execute_script("return arguments[0].textContent;", modal_family_div).strip()
                except TimeoutException:
                    print("  -> Details timed out, continuing with basic info.")
                    family_text = ""

                family_data, other_details = parse_family_text(family_text)

                # 4. Get Age/Profession
                age, profession = "", ""
                try:
                    info_div = driver.find_element(By.CSS_SELECTOR, "#ModalFalecimento div[class^='dados_morava']")
                    info_text = driver.execute_script("return arguments[0].textContent;", info_div).strip()
                    
                    age_match = re.search(r'COM (\d+) ANOS', info_text)
                    if age_match: age = age_match.group(1)

                    for line in info_text.split('\n'):
                        line = line.strip()
                        if "ANOS DE IDADE" in line or "MORAD" in line: continue
                        if line.startswith('(') and line.endswith(')'):
                            profession = line.replace('(', '').replace(')', '')
                except NoSuchElementException:
                    pass

                # 5. Close Modal via JS
                try:
                    close_btn = driver.find_element(By.CSS_SELECTOR, "#ModalFalecimento button.close")
                    driver.execute_script("arguments[0].click();", close_btn)
                    time.sleep(0.5) 
                except:
                    pass

                # Save Data
                record = {
                    "Name": name, "Date_of_Birth": dob, "Date_of_Death": dod,
                    "Age": age, "Profession": profession, "Other_Details": other_details
                }
                record.update(family_data)
                new_data.append(record)
                existing_signatures.add(signature)

            except Exception as e:
                print(f"Error scraping item {i}: {e}")
                continue

    finally:
        driver.quit()

    # Save Data
    if new_data:
        print(f"Saving {len(new_data)} new records...")
        new_df = pd.DataFrame(new_data)
        
        # Ensure columns are ordered nicely
        cols = ["Name", "Date_of_Birth", "Date_of_Death", "Age", "Profession", 
                "Pais", "Cônjuge", "Filhos", "Genros_Noras", "Netos", "Bisnetos", "Irmãos", "Outros_Familiares", "Other_Details", "UF"]
        
        # Add missing cols to df if they don't exist
        for c in cols:
            if c not in new_df.columns: new_df[c] = ""
        
        # Add UF column with state value
        new_df['UF'] = 'RS'
            
        new_df = new_df[cols] # Reorder

        if existing_data:
            old_df = pd.DataFrame(existing_data)
            combined_df = pd.concat([old_df, new_df], ignore_index=True)
        else:
            combined_df = new_df
            
        combined_df.to_csv(CSV_FILENAME, index=False, encoding='utf-8-sig')
        print("Done.")
    else:
        print("No new data found.")

if __name__ == "__main__":
    main()