import requests
from bs4 import BeautifulSoup
import pandas as pd # Used to save the data to a CSV file
import time
import os # We'll use this to check if the file exists, though pandas can do it

# --- MODIFICATION: Define constants ---
CSV_FILE = "obituaries.csv"
STOP_THRESHOLD = 20 # Stop after finding this many existing names
# ----------------------------------------

def load_existing_data():
    """
    Loads the existing CSV file into a DataFrame and returns it,
    along with a 'set' of all names for fast lookups.
    """
    try:
        # Load the CSV file
        existing_df = pd.read_csv(CSV_FILE)
        
        # Create a set of all names for O(1) lookup speed
        # This is much faster than searching a list or DataFrame
        existing_names = set(existing_df['Name'])
        
        print(f"Loaded {len(existing_names)} existing names from {CSV_FILE}.")
        return existing_df, existing_names
        
    except FileNotFoundError:
        # This is the first time running, the file doesn't exist
        print("CSV file not found. Will create a new one.")
        return pd.DataFrame(columns=["Name", "Date", "UF"]), set()
    except pd.errors.EmptyDataError:
        # The file exists but is empty
        print("CSV file is empty. Starting fresh.")
        return pd.DataFrame(columns=["Name", "Date", "UF"]), set()


def scrape_obituaries():
    """
    Scrapes new obituaries from jardimdemesquita.com.br.
    
    It stops scraping when it finds 20 names that are already
    in the CSV file and appends only the new findings.
    """
    
    # MODIFICATION: Load existing data first
    existing_df, existing_names = load_existing_data()
    
    base_url = "https://www.jardimdemesquita.com.br/obituarios/page/"
    total_pages = 538 # This is now the *maximum* pages, we'll stop early
    
    # MODIFICATION: We will only store *new* data here
    new_data_list = []
    
    # MODIFICATION: Counters for our stop condition
    duplicate_count = 0
    stop_scraping = False # Flag to break out of nested loops

    print(f"Starting scrape... Will stop when {STOP_THRESHOLD} existing names are found.")

    for page_num in range(1, total_pages + 1):
        # If the inner loop set the stop_scraping flag, break this loop too
        if stop_scraping:
            break

        current_url = f"{base_url}{page_num}/"
        print(f"Processing: {current_url}")

        try:
            response = requests.get(current_url, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                obituary_boxes = soup.find_all('div', class_='inner-our-obituaries-box')

                if not obituary_boxes:
                    print(f"  -> No obituaries found on page {page_num}. Stopping.")
                    break # Stop if a page has no data

                for box in obituary_boxes:
                    name_tag = box.find('h3', class_='media-heading')
                    date_container = box.find('span', class_='data')
                    
                    name = "N/A"
                    date = "N/A"

                    if name_tag:
                        name = name_tag.text.strip()

                    if date_container:
                        date_tag = date_container.find('span', class_='roboto')
                        if date_tag:
                            date = date_tag.text.strip()
                    
                    # --- MODIFICATION: The Core Logic Change ---
                    if name in existing_names:
                        # We found a name we already have
                        duplicate_count += 1
                        print(f"  -> Found duplicate {duplicate_count}/{STOP_THRESHOLD}: {name}")
                        
                        # Check if we've hit our stop limit
                        if duplicate_count >= STOP_THRESHOLD:
                            print(f"\nReached {STOP_THRESHOLD} duplicates. Stopping scrape.")
                            stop_scraping = True # Set flag to true
                            break # Break the *inner* loop (for box...)
                    
                    else:
                        # This is a NEW name!
                        # print(f"  -> NEW: {name}") # Uncomment for debugging
                        new_data_list.append({
                            "Name": name,
                            "Date": date,
                            "UF": "RJ"
                        })
                        # Add to the set so we don't add duplicates
                        # from this *same scraping session*
                        existing_names.add(name)
                    # ---------------------------------------------

            else:
                print(f"  -> Failed to retrieve page {page_num}. Status code: {response.status_code}")

            time.sleep(0.25)

        except requests.RequestException as e:
            print(f"  -> Error on page {page_num}: {e}")
            continue

    print("\nScraping complete.")

    # --- MODIFICATION: Save Logic ---
    if not new_data_list:
        print("No new records were found.")
    else:
        # Convert our list of new data into a DataFrame
        new_df = pd.DataFrame(new_data_list)
        
        # Combine the new DataFrame with the old one
        # The new records will appear at the top
        combined_df = pd.concat([new_df, existing_df], ignore_index=True)
        
        # Save the combined data, overwriting the old file
        combined_df.to_csv(CSV_FILE, index=False, encoding='utf-8')
        print(f"Successfully added {len(new_df)} new records to {CSV_FILE}.")
        print(f"Total records in file: {len(combined_df)}")
    # ---------------------------------

# Run the scraper
if __name__ == "__main__":
    scrape_obituaries()