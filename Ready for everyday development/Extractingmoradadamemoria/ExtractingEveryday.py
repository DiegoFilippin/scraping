import requests
import csv
import time
import os  # Added to check if the file exists

# --- Configuration ---

# The target API endpoint
BASE_URL = "https://moradadamemoria.com.br/morada/deceased/list"

# Parameters for the request
START = 0
LENGTH = 500  # Smaller batch size for faster checking
STOP_THRESHOLD = 20 # Stop after 20 consecutive duplicates

# Define the exact column headers for your CSV file
CSV_HEADERS = [
    "name",
    "date of birth",
    "burial city",
    "burial end date",
    "burial location",
    "burial start date",
    "burial state",
    "cortege start date",
    "cremation",
    "date of death",
    "funeral city",
    "funeral end date",
    "funeral location",
    "funeral start date",
    "funeral state"
]

# The name of your data file
OUTPUT_FILENAME = "morada_da_memoria_data.csv"

# --- End Configuration ---


def load_existing_ids(filename):
    """
    Reads the existing CSV and returns a set of unique IDs
    to prevent re-adding duplicates.
    We create a unique ID by combining name and date of death.
    """
    processed_ids = set()
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                name = row.get('name')
                dod = row.get('date of death')
                if name and dod:
                    unique_key = f"{name}|{dod}"
                    processed_ids.add(unique_key)
                    
        print(f"Loaded {len(processed_ids)} existing records from {filename}.")
        
    except FileNotFoundError:
        print("No existing CSV file found. Starting a new file.")
    except Exception as e:
        print(f"Error reading {filename}: {e}")
        
    return processed_ids

def save_new_data(new_records, filename, headers):
    """
    Appends a list of new records to the CSV file.
    Writes the header only if the file is new.
    """
    if not new_records:
        print("No new records to save.")
        return

    # Check if file exists to determine if we need to write a header
    file_exists = os.path.exists(filename)
    
    print(f"Appending {len(new_records)} new records to {filename}...")

    try:
        with open(filename, 'a', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=headers)
            
            # Write header only if the file did not exist
            if not file_exists:
                writer.writeheader()
                
            writer.writerows(new_records)
            
        print("Successfully appended new data.")
        
    except IOError as e:
        print(f"Error writing to file {filename}: {e}")

def main():
    """
    Main function to run the scraper.
    """
    # Load IDs from existing CSV file
    processed_ids = load_existing_ids(OUTPUT_FILENAME)
    
    # This list will ONLY store new data found in this run
    all_new_data = []

    consecutive_duplicate_count = 0
    stop_scraping = False
    current_start = START

    print("Starting data extraction...")

    while True:
        params = {
            'start': current_start,
            'length': LENGTH,
            'name': '',
            'funeralLocation': '',
            'state': '',
            'dateType': '',
            'startDate': 'null',
            'endDate': 'null',
            'customized': 'true'
        }

        print(f"Fetching {LENGTH} records starting from {current_start}...")

        try:
            response = requests.get(BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()
            records_list = data.get('data', {}).get('list', [])

            # --- STOP CONDITION 1: API returns no more data ---
            if not records_list:
                print("API returned no more records. Ending extraction.")
                break
                
            print(f"Successfully fetched {len(records_list)} records.")

            for item in records_list:
                # Create the unique key for this item
                name = item.get("name")
                dod = item.get("deathDateText")
                
                if not name or not dod:
                    print("Skipping record with missing name or date of death.")
                    continue
                    
                unique_key = f"{name}|{dod}"

                # --- STOP CONDITION 2: Check for duplicates ---
                if unique_key in processed_ids:
                    consecutive_duplicate_count += 1
                    print(f"  Found existing record ({consecutive_duplicate_count}/{STOP_THRESHOLD}): {name}")
                    
                    if consecutive_duplicate_count >= STOP_THRESHOLD:
                        print(f"\nReached {STOP_THRESHOLD} consecutive existing records. Stopping.")
                        stop_scraping = True
                        break  # Stop processing this batch
                else:
                    # This is a new record
                    consecutive_duplicate_count = 0  # Reset counter
                    processed_ids.add(unique_key)  # Add to set to avoid duplicates during this run
                    
                    # Extract data for the new record
                    row_data = {
                        "name": name,
                        "date of birth": item.get("birthdayDateText"),
                        "burial city": item.get("burialCity"),
                        "burial end date": item.get("burialEndDateText"),
                        "burial location": item.get("burialLocation"),
                        "burial start date": item.get("burialStartDateText"),
                        "burial state": item.get("burialState"),
                        "cortege start date": item.get("cortegeStartDateText"),
                        "cremation": item.get("cremation"),
                        "date of death": dod,
                        "funeral city": item.get("funeralCity"),
                        "funeral end date": item.get("funeralEndDateText"),
                        "funeral location": item.get("funeralLocation"),
                        "funeral start date": item.get("funeralStartDateText"),
                        "funeral state": item.get("funeralState")
                    }
                    all_new_data.append(row_data)

            if stop_scraping:
                break  # Stop the outer 'while True' loop

            # Increment the 'start' parameter for the next page
            current_start += LENGTH
            
            # (Optional) Be polite to the server
            # time.sleep(0.5) 

        except requests.exceptions.RequestException as e:
            print(f"An error occurred during the request: {e}")
            break
        except Exception as e:
            print(f"An error occurred while processing data: {e}")
            break

    # --- Writing to CSV ---
    # This will only save the new records found in this session
    save_new_data(all_new_data, OUTPUT_FILENAME, CSV_HEADERS)
    print(f"\nScraping complete. Total new records added: {len(all_new_data)}")


# Run the main script
if __name__ == "__main__":
    main()