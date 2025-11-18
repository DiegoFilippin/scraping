import requests
from bs4 import BeautifulSoup
import csv
from datetime import datetime
import time

def calculate_age(dob_str, dod_str):
    """Calculates age in years given date of birth and date of death strings."""
    if not dob_str or not dod_str:
        return None
    try:
        # Handle placeholder or invalid dates
        if dob_str == '00/00/0000' or dod_str == '00/00/0000':
            return None
            
        dob = datetime.strptime(dob_str, '%d/%m/%Y')
        dod = datetime.strptime(dod_str, '%d/%m/%Y')
        
        # Ensure death date is after birth date
        if dod < dob:
            return None 
            
        # Calculate age
        age = dod.year - dob.year - ((dod.month, dod.day) < (dob.month, dob.day))
        return age
    except ValueError:
        # Date parsing failed (e.g., malformed date string)
        print(f"Could not parse dates: DOB '{dob_str}', DOD '{dod_str}'")
        return None

def scrape_obituaries():
    """
    Scrapes obituary data from funerariaipiranga.com.br from page 1 to 342.
    Saves the data to 'obituaries.csv'.
    """
    base_url = "https://funerariaipiranga.com.br/obituario"
    num_pages = 342
    
    output_filename = 'obituaries.csv'
    existing_rows_set = set()
    file_existed = False
    
    try:
        # Try to read the existing CSV file
        with open(output_filename, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Use a tuple of key fields for set-based lookup
                row_key = (row.get('name'), row.get('date_of_birth'), row.get('date_of_death'))
                existing_rows_set.add(row_key)
        
        if existing_rows_set:
            file_existed = True
        print(f"Loaded {len(existing_rows_set)} existing records from {output_filename}.")
        
    except FileNotFoundError:
        print(f"{output_filename} not found. Will create a new file.")
    except Exception as e:
        print(f"Error reading {output_filename}: {e}. Starting fresh.")
        existing_rows_set = set() # Reset on other read errors
    
    new_obituaries = [] # This list will only hold new records
    
    # Set headers to mimic a browser
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    print(f"Starting scrape of {num_pages} pages...")
    
    consecutive_match_count = 0
    stop_scraping = False

    for page in range(1, num_pages + 1):
        page_url = f"{base_url}?page={page}"
        print(f"Scraping page {page}/{num_pages} - {page_url}")
        
        try:
            # Make the HTTP request
            response = requests.get(page_url, headers=headers, timeout=10)
            response.raise_for_status()  # Raise an exception for bad status codes
            
            # Parse the HTML content
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find all obituary boxes
            boxes = soup.find_all('div', class_='box-obituario')
            
            if not boxes:
                print(f"No obituary boxes found on page {page}. Might be the end.")
                # It's possible the total page count is inexact.
                # If we get a page with no boxes, we can stop.
                # break 
                # For this task, we will continue as requested to 342.

            for box in boxes:
                data = {
                    'name': None,
                    'date_of_birth': None,
                    'date_of_death': None,
                    'age': None,
                    'UF': 'RS'
                }
                
                try:
                    # Extract name
                    name_tag = box.find('p', class_='nome-pessoa')
                    if name_tag:
                        data['name'] = name_tag.get_text(strip=True)

                    # Extract date of birth
                    dob_img = box.find('img', src=lambda s: s and 'estrela.webp' in s)
                    # The date is in the next text node sibling
                    if dob_img and dob_img.next_sibling and isinstance(dob_img.next_sibling, str):
                        data['date_of_birth'] = dob_img.next_sibling.strip()

                    # Extract date of death
                    dod_img = box.find('img', src=lambda s: s and 'cruz.webp' in s)
                    # The date is in the next text node sibling
                    if dod_img and dod_img.next_sibling and isinstance(dod_img.next_sibling, str):
                        data['date_of_death'] = dod_img.next_sibling.strip()

                    # Calculate age
                    data['age'] = calculate_age(data['date_of_birth'], data['date_of_death'])
                    
                    # --- NEW LOGIC ---
                    # Create a key for set comparison
                    row_key = (data['name'], data['date_of_birth'], data['date_of_death'])
                    
                    if row_key in existing_rows_set:
                        # This is an old record we already have
                        consecutive_match_count += 1
                        # print(f"Match #{consecutive_match_count}: {data['name']}") # Uncomment for debugging
                        if consecutive_match_count >= 20:
                            print("Found 20 consecutive existing records. Stopping scrape.")
                            stop_scraping = True
                            break # Break from the inner 'for box in boxes' loop
                    else:
                        # This is a new record
                        consecutive_match_count = 0 # Reset counter
                        new_obituaries.append(data)
                        # Add to set to avoid duplicates within this same run
                        existing_rows_set.add(row_key)
                    # --- END NEW LOGIC ---
                
                except Exception as e:
                    print(f"Error parsing an obituary box: {e}")
                    
            # Check the flag to break the outer (page) loop
            if stop_scraping:
                break
                    
        except requests.exceptions.RequestException as e:
            print(f"Error fetching page {page}: {e}")
            
        # Be polite to the server by adding a small delay
        time.sleep(0.5)
        
        # Also break outer loop here if flag was set
        if stop_scraping:
            break

    print(f"\nScraping complete. Found {len(new_obituaries)} new obituaries.")

    # Write *new* data to the CSV file
    if new_obituaries:
        headers = ['name', 'date_of_birth', 'date_of_death', 'age', 'UF']
        
        print(f"Appending {len(new_obituaries)} new records to {output_filename}...")
        
        try:
            # Open in 'a' (append) mode
            with open(output_filename, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=headers)
                
                # Only write the header if the file did NOT exist before
                if not file_existed:
                    writer.writeheader()
                    
                writer.writerows(new_obituaries)
            print("Successfully appended new data.")
        except IOError as e:
            print(f"Error writing to CSV file: {e}")
    else:
        print("No new data to append.")

if __name__ == "__main__":
    scrape_obituaries()