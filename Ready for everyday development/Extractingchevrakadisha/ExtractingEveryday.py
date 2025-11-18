import requests
import csv
import time
from datetime import datetime
from bs4 import BeautifulSoup
import os # Added to check if file exists

# --- Configuration ---

# Get the current year and month automatically
now = datetime.now()
current_year = now.year
current_month = now.month

# Base URL
base_url = "https://chevrakadisha.org.br/preserve/historico-de-obitos/"

# The main CSV file
output_filename = "obituaries.csv"

# Set a User-Agent header to mimic a browser
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- End of Configuration ---

print(f"Starting update for {current_month}/{current_year}.")
print(f"Data will be checked against {output_filename}")

# --- 1. Read existing data to prevent duplicates ---
existing_rows = set()
file_exists = os.path.isfile(output_filename)

if file_exists:
    try:
        with open(output_filename, mode='r', newline='', encoding='utf-8') as csv_file:
            csv_reader = csv.reader(csv_file)
            
            # Skip the header
            try:
                next(csv_reader)
            except StopIteration:
                pass # File is empty, which is fine
            
            # Load all existing rows into the set
            for row in csv_reader:
                if len(row) >= 3:
                    # Store as a tuple (falecido, data, idade)
                    existing_rows.add((row[0], row[1], row[2]))
        print(f"  Loaded {len(existing_rows)} existing records from {output_filename}.")
    
    except IOError as e:
        print(f"  Error reading {output_filename}. {e}")
        # If we can't read it, we'll just create a new one
        file_exists = False
    except Exception as e:
        print(f"  An unexpected error occurred reading the file: {e}")
        file_exists = False
else:
    print(f"  File not found. A new file '{output_filename}' will be created.")

# --- 2. Scrape current month and append new data ---
new_rows_added = 0
url = f"{base_url}{current_year}/{current_month}"
print(f"Scraping {url} ...")

try:
    # Open the CSV file in 'append' mode
    with open(output_filename, mode='a', newline='', encoding='utf-8') as csv_file:
        csv_writer = csv.writer(csv_file)
        
        # If the file is new, write the header row
        if not file_exists:
            csv_writer.writerow(["FALECIDO", "DATA", "IDADE", "UF"])
            print("  Wrote new header row.")
        
        try:
            # Send the HTTP request
            response = requests.get(url, headers=headers, timeout=10)
            
            # Check if the request was successful
            if response.status_code == 200:
                # Parse the HTML content
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Find the table body
                table_body = soup.find('tbody', class_='text-table')
                
                if table_body:
                    rows = table_body.find_all('tr')
                    
                    if not rows:
                        print(f"  No obituaries found for this month.")
                    
                    for row in rows:
                        cells = row.find_all('td')
                        
                        if len(cells) >= 5:
                            # Extract the required data
                            falecido = cells[0].text.strip()
                            data = cells[1].text.strip()
                            idade = cells[4].text.strip()
                            
                            # Create a tuple for comparison
                            row_tuple = (falecido, data, idade)
                            
                            # --- 3. Check for duplicates ---
                            if row_tuple not in existing_rows:
                                # This is a new record, write it!
                                csv_writer.writerow([falecido, data, idade, 'SP'])
                                
                                # Add it to the set so we don't add it again (if it's duplicated on the page)
                                existing_rows.add(row_tuple)
                                new_rows_added += 1
                                
                else:
                    print(f"  No data table (tbody.text-table) found on {url}")
                    
            else:
                print(f"  Failed to retrieve {url}. Status code: {response.status_code}")
        
        except requests.exceptions.RequestException as e:
            # Handle network errors (timeout, connection error, etc.)
            print(f"  An error occurred while fetching {url}: {e}")

    print(f"\nUpdate finished successfully.")
    print(f"  Added {new_rows_added} new records to {output_filename}.")

except IOError as e:
    print(f"Error: Could not open or write to file {output_filename}. {e}")
except Exception as e:
    print(f"An unexpected error occurred: {e}")