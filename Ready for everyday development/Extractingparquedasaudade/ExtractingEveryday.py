import requests
import csv
import time
import os  # Needed to check if the file exists

# --- Configuration ---
URL = "https://parquedasaudade.ddns.net/sepultadoslista"
OUTPUT_CSV_FILE = "obituaries.csv"
# Note: Only these fields are used for duplicate detection
# UF column is excluded since it doesn't exist in newly scraped data
FIELD_NAMES = ["nome", "data", "local"]

# --- Loop Control ---
STOP_THRESHOLD = 20  # Stop if 20 or more duplicates are found
LOOP_DELAY_SECONDS = 300  # Wait 5 minutes (300 seconds) between checks

def load_seen_data():
    """Reads the existing CSV file and returns a set of unique rows for fast lookup."""
    seen_set = set()
    file_exists = os.path.exists(OUTPUT_CSV_FILE)
    
    if not file_exists:
        print(f"No existing file found at '{OUTPUT_CSV_FILE}'. Will create a new one.")
        return seen_set, False  # Return an empty set and False (file doesn't exist)

    try:
        with open(OUTPUT_CSV_FILE, 'r', newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                # Create a unique "key" for each row based on the fields we care about
                # .strip() cleans up extra whitespace, making comparisons more reliable
                nome = row.get('nome', '').strip()
                data = row.get('data', '').strip()
                local = row.get('local', '').strip()
                
                # Add this unique tuple to our set
                seen_set.add((nome, data, local))
                
    except Exception as e:
        print(f"Error reading {OUTPUT_CSV_FILE}: {e}")
        
    print(f"Loaded {len(seen_set)} existing records from {OUTPUT_CSV_FILE}.")
    return seen_set, True # Return the set and True (file exists)

def fetch_api_data():
    """Fetches and returns the JSON data from the API."""
    print(f"Fetching data from {URL}...")
    try:
        response = requests.get(URL, verify=False) # verify=False to avoid SSL errors
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data: {e}")
        return None # Return None if the request failed

# --- Main Script ---
print("Starting monitoring script...")
seen_data, file_exists = load_seen_data()

while True:
    api_data = fetch_api_data()
    
    if api_data is None:
        print(f"Failed to fetch data. Retrying in {LOOP_DELAY_SECONDS} seconds...")
        time.sleep(LOOP_DELAY_SECONDS)
        continue # Skip the rest of this loop and try again

    duplicate_count = 0
    new_rows_to_add = []

    # Process the data we just fetched
    for item in api_data:
        # Normalize the new data for comparison, just like we did with the file
        nome = item.get('nome', '').strip()
        data = item.get('data', '').strip()
        local = item.get('local', '').strip()
        row_tuple = (nome, data, local)

        # Compare against our 'seen' data
        if row_tuple in seen_data:
            duplicate_count += 1
        else:
            # This is a new row!
            new_rows_to_add.append(item)  # Add the *original dictionary* to our list
            seen_data.add(row_tuple)      # Add the new tuple to 'seen' so we don't add duplicates
            
    print(f"Fetch complete. Found {len(new_rows_to_add)} new rows and {duplicate_count} existing rows.")

    # --- Stop Condition Check ---
    if duplicate_count >= STOP_THRESHOLD:
        print(f"Found {duplicate_count} duplicates, which meets the threshold of {STOP_THRESHOLD}.")
        print("Stopping script.")
        break  # Exit the 'while True' loop

    # --- Append New Data (if any) ---
    if new_rows_to_add:
        print(f"Appending {len(new_rows_to_add)} new rows to {OUTPUT_CSV_FILE}...")
        try:
            # Open in 'a' (append) mode
            with open(OUTPUT_CSV_FILE, 'a', newline='', encoding='utf-8') as csvfile:
                # We tell the writer to ignore extra fields from the API
                writer = csv.DictWriter(csvfile, fieldnames=FIELD_NAMES, extrasaction='ignore')
                
                # If the file didn't exist before this run, write the header
                if not file_exists:
                    writer.writeheader()
                    file_exists = True # Mark as existing so we don't write headers again
                
                # Write all the new rows
                writer.writerows(new_rows_to_add)
            print("Successfully appended new data.")
        except Exception as e:
            print(f"Error writing to CSV: {e}")
    else:
        print("No new data to add.")

    # --- Wait for the next check ---
    print(f"Waiting for {LOOP_DELAY_SECONDS} seconds before next check...")
    print("--------------------------------------------------")
    time.sleep(LOOP_DELAY_SECONDS)