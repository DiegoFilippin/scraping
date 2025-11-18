import requests
from bs4 import BeautifulSoup
import csv
from datetime import date, timedelta, datetime
import time

def scrape_obituaries(start_date, end_date, output_csv):
    """
    Scrapes obituaries from diarinho.net for a given date range
    and saves them to a CSV file.

    Args:
        start_date (date): The start date (inclusive).
        end_date (date): The end date (inclusive).
        output_csv (str): The name of the output CSV file.
    """
    
    print(f"Starting scrape for {start_date} to {end_date}...")
    print(f"Output will be saved to {output_csv}")
    
    base_url = "https://diarinho.net/obituario.php?data="
    
    # Use a set to store data and automatically handle duplicates
    scraped_data = set()

    # --- Load existing data from CSV to avoid duplicates ---
    print(f"Loading existing data from {output_csv} (if any)...")
    try:
        with open(output_csv, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            # Skip header
            try:
                next(reader) 
            except StopIteration:
                # File is empty
                pass 
            
            for row in reader:
                if len(row) >= 2: # Ensure it's a valid row
                    scraped_data.add((row[0], row[1])) # Add (date, name) tuple
        print(f"Loaded {len(scraped_data)} existing unique entries.")
    except FileNotFoundError:
        print("  -> No existing file found. Will create a new one.")
    except Exception as e:
        print(f"  -> Error loading existing CSV: {e}")
    
    current_date = start_date
    
    # Loop from start_date to end_date, inclusive
    while current_date <= end_date:
        # Format date for the URL (YYYY-MM-DD)
        date_str_url = current_date.strftime('%Y-%m-%d')
        url = f"{base_url}{date_str_url}"
            
        print(f"Scraping page for: {date_str_url}")
            
        try:
            # Fetch the page
            response = requests.get(url, timeout=10)
            # Raise an error for bad status codes (4xx or 5xx)
            response.raise_for_status()
                
            soup = BeautifulSoup(response.text, 'html.parser')
                
            # Find the main data card
            card = soup.find('div', class_='w3-card-2')
            
            if not card:
                print(f"  -> No data card found for {date_str_url}.")
                # Move to the next date
                current_date += timedelta(days=1)
                time.sleep(0.5) # Be polite to the server
                continue
            
            # 1. Extract and process the date
            date_p = card.find('p', class_='datas_interno')
            if not date_p:
                print(f"  -> No publication date found for {date_str_url}.")
                current_date += timedelta(days=1)
                time.sleep(0.5)
                continue

            # Text is like "Publicado em 06/11/2025"
            pub_date_text = date_p.get_text(strip=True).split(' ')[-1]
            
            # Convert publication date string to a date object
            try:
                pub_date = datetime.strptime(pub_date_text, '%d/%m/%Y').date()
            except ValueError:
                print(f"  -> Could not parse date: {pub_date_text}")
                current_date += timedelta(days=1)
                time.sleep(0.5)
                continue
            
            # Calculate the *actual* obituary date (1 day before publication)
            obituary_date = pub_date - timedelta(days=1)
            # Format it for the CSV (DD/MM/YYYY)
            obituary_date_str_csv = obituary_date.strftime('%d/%m/%Y')
            
            # 2. Extract the names
            name_paragraphs = card.find_all('p', class_='p1')
            names_found = 0
            
            for p in name_paragraphs:
                # Use get_text with a separator to handle <br> tags gracefully.
                # 'Registro...<br>NAME' becomes 'Registro...|NAME'
                # 'NAME' becomes 'NAME'
                text_with_separator = p.get_text(separator='|', strip=True)
                
                # Split by the separator and take the last part.
                # 'Registro...|NAME'.split('|')[-1] -> 'NAME'
                # 'NAME'.split('|')[-1] -> 'NAME'
                name = text_with_separator.split('|')[-1].strip()
                
                # Filter out empty strings that result from <p></p>
                if name:
                    # Add the (date, name) tuple to the set
                    # Duplicates will be ignored automatically
                    scraped_data.add((obituary_date_str_csv, name))
                    names_found += 1
            
            if names_found > 0:
                print(f"  -> Found {names_found} names for obituary date {obituary_date_str_csv}.")
            # No else: pass needed, if 0 names are found, we just continue

        except requests.exceptions.HTTPError as http_err:
            print(f"  -> HTTP error for {date_str_url}: {http_err}")
        except requests.exceptions.RequestException as err:
            print(f"  -> Failed to fetch {date_str_url}: {err}")
            
        # Move to the next date
        current_date += timedelta(days=1)
        # Add a small delay to be respectful to the server
        time.sleep(0.5) 

    print("\n---------------------------------")
    print("Scraping complete!")
    print(f"Total unique entries (old + new): {len(scraped_data)}.")
    
    # --- Write the unique, sorted data to the CSV file ---
    print(f"Writing data to {output_csv}...")
    try:
        # Sort the data: primary sort by date, secondary by name
        # We parse the date string back to a date object for correct sorting
        sorted_data = sorted(
            list(scraped_data), 
            key=lambda x: (datetime.strptime(x[0], '%d/%m/%Y').date(), x[1])
        )
        
        with open(output_csv, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write the header row
            writer.writerow(['date', 'name', 'UF'])
            # Write all unique data rows with UF column
            writer.writerows([row + ('SC',) for row in sorted_data])
            
        print("Successfully saved unique data.")
        
    except Exception as e:
        print(f"Error writing to CSV file: {e}")

    print("---------------------------------")


# --- Configuration ---

# Set date range dynamically
TODAY = date.today()
START_DATE = TODAY - timedelta(days=30)
END_DATE = TODAY

# Define the output file name
OUTPUT_FILE = 'obituaries.csv'

# --- Run the scraper ---
if __name__ == "__main__":
    scrape_obituaries(START_DATE, END_DATE, OUTPUT_FILE)