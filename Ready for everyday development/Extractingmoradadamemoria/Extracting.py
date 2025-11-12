import requests
import csv
import time

# The target API endpoint
BASE_URL = "https://moradadamemoria.com.br/morada/deceased/list"

# Parameters for the request
# We start at 0 and fetch 5000 at a time
START = 0
LENGTH = 5000  # You can adjust this batch size if needed

# This list will store all the dictionaries of extracted data
all_deceased_data = []

# Define the exact column headers you want in your CSV file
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

# The name of the output file
OUTPUT_FILENAME = "morada_da_memoria_data.csv"

print("Starting data extraction...")

while True:
    # Set up the query parameters for this loop's request
    params = {
        'start': START,
        'length': LENGTH,
        'name': '',
        'funeralLocation': '',
        'state': '',
        'dateType': '',
        'startDate': 'null',
        'endDate': 'null',
        'customized': 'true'
    }

    print(f"Fetching records starting from {START}...")

    try:
        # Make the GET request to the API
        response = requests.get(BASE_URL, params=params)
        
        # Raise an HTTPError for bad responses (4xx or 5xx)
        response.raise_for_status()
        
        # Parse the JSON response
        data = response.json()
        
        # Access the list of records
        # Based on your structure, it's in data['data']['list']
        records_list = data.get('data', {}).get('list', [])

        # --- STOP CONDITION ---
        # If the list is empty, it means no more data was returned
        if not records_list:
            print("No more records found. Ending extraction.")
            break
            
        print(f"Successfully fetched {len(records_list)} records.")

        # Process each record in the current batch
        for item in records_list:
            # Create a dictionary for the current row
            # We map the JSON keys to your desired CSV headers
            row_data = {
                "name": item.get("name"),
                "date of birth": item.get("birthdayDateText"),
                "burial city": item.get("burialCity"),
                "burial end date": item.get("burialEndDateText"),
                "burial location": item.get("burialLocation"),
                "burial start date": item.get("burialStartDateText"),
                "burial state": item.get("burialState"),
                "cortege start date": item.get("cortegeStartDateText"),
                "cremation": item.get("cremation"),
                "date of death": item.get("deathDateText"),
                "funeral city": item.get("funeralCity"),
                "funeral end date": item.get("funeralEndDateText"),
                "funeral location": item.get("funeralLocation"),
                "funeral start date": item.get("funeralStartDateText"),
                "funeral state": item.get("funeralState")
            }
            # Add this row's data to our main list
            all_deceased_data.append(row_data)

        # Increment the 'start' parameter for the next page
        START += LENGTH
        
        # (Optional) Be polite to the server by waiting a moment
        # time.sleep(0.5) 

    except requests.exceptions.RequestException as e:
        print(f"An error occurred during the request: {e}")
        break  # Stop the loop if there's a network error
    except Exception as e:
        print(f"An error occurred while processing data: {e}")
        break

# --- Writing to CSV ---
if all_deceased_data:
    print(f"\nTotal records extracted: {len(all_deceased_data)}")
    print(f"Writing data to {OUTPUT_FILENAME}...")
    
    try:
        with open(OUTPUT_FILENAME, 'w', newline='', encoding='utf-8') as csvfile:
            # Use DictWriter to easily write our list of dictionaries
            # 'fieldnames' ensures the columns are in the correct order
            writer = csv.DictWriter(csvfile, fieldnames=CSV_HEADERS)
            
            # Write the header row (e.g., "name", "date of birth", etc.)
            writer.writeheader()
            
            # Write all the data rows
            writer.writerows(all_deceased_data)
            
        print("Successfully saved data to CSV.")
        
    except IOError as e:
        print(f"Error writing to file {OUTPUT_FILENAME}: {e}")
else:
    print("No data was extracted, so no CSV file was created.")