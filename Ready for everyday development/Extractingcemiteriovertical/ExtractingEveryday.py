import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import time
import os # To check if the file exists

OUTPUT_FILENAME = 'obituaries.csv'

def calculate_age(dob_str, dod_str):
    """Calculates age in years given date of birth and date of death strings."""
    try:
        # Check for empty strings, which can be scraped
        if not dob_str or not dod_str:
            return None
        
        dob = datetime.strptime(dob_str, '%d/%m/%Y')
        dod = datetime.strptime(dod_str, '%d/%m/%Y')

        age = dod.year - dob.year
        if (dod.month, dod.day) < (dob.month, dob.day):
            age -= 1
        return age
    except (ValueError, TypeError):
        return None

def load_existing_data(filename):
    """Loads existing CSV data into a DataFrame and a Set for quick lookup."""
    columns = ['name', 'date_of_birth', 'date_of_death', 'age', 'UF']
    
    if not os.path.exists(filename):
        print("No existing CSV found. Starting fresh.")
        # Return an empty DataFrame and an empty set
        return pd.DataFrame(columns=columns), set()

    print(f"Loading existing data from '{filename}'...")
    try:
        df = pd.read_csv(filename)
        # Convert NaNs (which read_csv creates from empty fields) back to None 
        # for accurate tuple comparison with scraped 'None' values.
        df_for_set = df[['name', 'date_of_birth', 'date_of_death']].where(pd.notnull(df), None)
        
        # Create a set of tuples for O(1) average-time lookup
        records_set = set(df_for_set.itertuples(index=False, name=None))
        print(f"Loaded {len(records_set)} existing unique records.")
        return df, records_set
        
    except pd.errors.EmptyDataError:
        print("Existing CSV is empty. Starting fresh.")
        return pd.DataFrame(columns=columns), set()
    except Exception as e:
        print(f"Error loading CSV: {e}. Starting fresh.")
        return pd.DataFrame(columns=columns), set()

def run_scraper():
    """Main function to run the scraper."""
    
    # Load existing data first
    df_existing, existing_records = load_existing_data(OUTPUT_FILENAME)
    
    # This list will only hold NEWLY found records
    new_data_list = []
    
    # Scraping control variables
    page_num = 1
    consecutive_duplicate_count = 0
    stop_scraping = False

    print("--- Starting Scraper ---")

    while not stop_scraping:
        url = f"https://cemiteriovertical.com.br/obituario/page/{page_num}/"
        print(f"Scraping page {page_num}... (Consecutive duplicates: {consecutive_duplicate_count})")

        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            obituaries = soup.find_all('li', class_='obituary__item')

            if not obituaries:
                print(f"No obituaries found on page {page_num}. Reached the end.")
                stop_scraping = True
                break

            for item in obituaries:
                # Scrape data, defaulting to None if tag is missing
                name_tag = item.find('h2', class_='obituary__title')
                name = name_tag.find('a').get_text(strip=True) if name_tag and name_tag.find('a') else None

                dob_tag = item.find('div', class_='obituary__date--born')
                dob = dob_tag.get_text(strip=True) if dob_tag else None

                dod_tag = item.find('div', class_='obituary__date--dead')
                dod = dod_tag.get_text(strip=True) if dod_tag else None

                # Create a unique tuple for this record
                record_tuple = (name, dob, dod)

                # Check if this record is a duplicate
                if record_tuple in existing_records:
                    consecutive_duplicate_count += 1
                else:
                    # It's a new record!
                    consecutive_duplicate_count = 0 # Reset the counter
                    
                    # Add to our set in memory so we don't count it again in this run
                    existing_records.add(record_tuple) 
                    
                    # Calculate age and add to our list of NEW data
                    age = calculate_age(dob, dod)
                    new_data_list.append({
                        'name': name,
                        'date_of_birth': dob,
                        'date_of_death': dod,
                        'age': age,
                        'UF': 'PR'
                    })

                # Check the stopping condition
                if consecutive_duplicate_count >= 20:
                    print(f"Found {consecutive_duplicate_count} consecutive duplicates. Stopping.")
                    stop_scraping = True
                    break # Stop processing this page

            # Go to the next page
            page_num += 1
            time.sleep(0.5) # Be polite to the server

        except requests.exceptions.RequestException as e:
            print(f"Error on page {page_num}: {e}. Stopping scrape.")
            stop_scraping = True

    # --- End of while loop ---
    
    print("\n--- Scraping Complete ---")

    if not new_data_list:
        print("No new records were found. The CSV file is already up-to-date.")
        return

    print(f"Found {len(new_data_list)} new unique records.")
    
    # Create a DataFrame from the new data
    df_new = pd.DataFrame(new_data_list)
    
    # Combine the old DataFrame with the new one
    df_combined = pd.concat([df_existing, df_new], ignore_index=True)
    
    # Drop any potential duplicates that might have been introduced
    # Use the same subset to be sure
    df_combined.drop_duplicates(subset=['name', 'date_of_birth', 'date_of_death'], keep='first', inplace=True)

    # Save the combined, unique data back to the file
    try:
        df_combined.to_csv(OUTPUT_FILENAME, index=False, encoding='utf-8-sig')
        print(f"Successfully updated '{OUTPUT_FILENAME}' with {len(df_combined)} total records.")
    except Exception as e:
        print(f"Error saving data to CSV: {e}")

# --- Run the scraper ---
if __name__ == "__main__":
    run_scraper()