import requests
import csv
import time
from bs4 import BeautifulSoup

# --- Configuration ---

# Define the date range
start_year = 1910
end_year = 2025
start_month = 1  # Starting month for the start_year
end_month = 11 # Ending month for the end_year

# Base URL
base_url = "https://chevrakadisha.org.br/preserve/historico-de-obitos/"

# Output CSV file
output_filename = "obitos_chevra_kadisha.csv"

# Set a User-Agent header to mimic a browser
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- End of Configuration ---

print(f"Starting scrape. Data will be saved to {output_filename}")

# Open the CSV file for writing
try:
    with open(output_filename, mode='w', newline='', encoding='utf-8') as csv_file:
        csv_writer = csv.writer(csv_file)
        
        # Write the header row as requested
        csv_writer.writerow(["FALECIDO", "DATA", "IDADE"])

        # Iterate through the years
        for year in range(start_year, end_year + 1):
            
            # Determine the month range for the current year
            
            # For the first year, start at start_month
            current_start_month = start_month if year == start_year else 1
            
            # For the last year, end at end_month
            current_end_month = end_month if year == end_year else 12
            
            # Iterate through the months
            for month in range(current_start_month, current_end_month + 1):
                
                # Construct the full URL
                url = f"{base_url}{year}/{month}"
                print(f"Scraping {url} ...")
                
                try:
                    # Send the HTTP request
                    response = requests.get(url, headers=headers, timeout=10)
                    
                    # Check if the request was successful
                    if response.status_code == 200:
                        # Parse the HTML content
                        soup = BeautifulSoup(response.content, 'html.parser')
                        
                        # Find the table body using the class you provided
                        table_body = soup.find('tbody', class_='text-table')
                        
                        if table_body:
                            # Find all table rows
                            rows = table_body.find_all('tr')
                            
                            if not rows:
                                print(f"  No obituaries found for this month.")
                                
                            for row in rows:
                                # Find all cells (<td>) in the row
                                cells = row.find_all('td')
                                
                                # Ensure the row has enough columns
                                if len(cells) >= 5:
                                    # Extract the required data and clean whitespace
                                    falecido = cells[0].text.strip()
                                    data = cells[1].text.strip()
                                    idade = cells[4].text.strip()
                                    
                                    # Write the data to the CSV file
                                    csv_writer.writerow([falecido, data, idade])
                        else:
                            print(f"  No data table (tbody.text-table) found on {url}")
                            
                    else:
                        print(f"  Failed to retrieve {url}. Status code: {response.status_code}")
                
                except requests.exceptions.RequestException as e:
                    # Handle network errors (timeout, connection error, etc.)
                    print(f"  An error occurred while fetching {url}: {e}")
                
                # Be polite to the server: add a small delay between requests
                time.sleep(0.5) # 0.5 second delay

    print(f"\nScraping finished successfully. Data saved to {output_filename}")

except IOError as e:
    print(f"Error: Could not open or write to file {output_filename}. {e}")
except Exception as e:
    print(f"An unexpected error occurred: {e}")