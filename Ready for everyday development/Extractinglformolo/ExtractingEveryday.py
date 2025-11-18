import requests
import csv
from bs4 import BeautifulSoup
import re # Import regex for more robust age extraction
import os # Import 'os' to check if the file exists

def get_existing_entries(csv_file):
    """Reads an existing CSV and returns a set of unique entries."""
    entries = set()
    if not os.path.exists(csv_file):
        return entries
    
    try:
        with open(csv_file, mode='r', newline='', encoding='utf-8') as file:
            reader = csv.reader(file)
            try:
                next(reader) # Skip header row
            except StopIteration:
                return entries # File is empty
            
            for row in reader:
                if len(row) >= 3: # Ensure row has at least name, dob, dod
                    # Create a unique tuple for the entry
                    entry_tuple = (row[0], row[1], row[2]) # (name, date_of_birth, date_of_death)
                    entries.add(entry_tuple)
    except Exception as e:
        print(f"Warning: Could not read existing file {csv_file}. A new file will be written. Error: {e}")
    
    return entries

def scrape_obituaries(url, output_file):
    """
    Scrapes obituary information from the website's AJAX endpoint
    and saves it to a CSV file.

    Args:
        url (str): The URL of the AJAX endpoint to scrape.
        output_file (str): The name of the CSV file to create.
    """
    
    # Set a User-Agent header to mimic a real browser
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Referer': 'https://lformolo.com.br/obituario/ver-tudo' # Good practice to include a referer
    }
    
    # This is the data the page sends via JavaScript to get all obituaries
    payload = {
        'ver_tudo': 'true'
    }

    # --- MODIFICATION ---
    # Read existing entries from the CSV to prevent duplicates
    file_exists = os.path.exists(output_file)
    existing_entries = get_existing_entries(output_file)
    if file_exists:
        print(f"Found {len(existing_entries)} existing entries in {output_file}.")

    print(f"Attempting to fetch data from {url} via POST...")
    
    try:
        # --- MODIFICATION ---
        # Instead of requests.get(url), we use requests.post(url, data=payload)
        # to replicate the JavaScript AJAX call.
        response = requests.post(url, data=payload, headers=headers)
        # Raise an exception if the request was unsuccessful
        response.raise_for_status()
        
        # The response.content now contains *only* the HTML for the obituaries
        print("Successfully fetched data. Parsing HTML...")

        # Parse the HTML content of the page
        # Note: response.content is the raw HTML snippet returned by the server
        soup = BeautifulSoup(response.content, 'html.parser')

        # Find all 'div' elements with the class 'pessoa'
        # This should work now!
        people = soup.find_all('div', class_='pessoa')

        if not people:
            print("No entries found with the class 'pessoa'. The website structure might have changed,")
            print("or the AJAX endpoint did not return the expected data.")
            return

        print(f"Found {len(people)} entries. Comparing with existing data...")
        new_entries_added = 0

        # --- MODIFICATION ---
        # Open the output CSV file in 'append' (a) mode
        with open(output_file, mode='a', newline='', encoding='utf-8') as file:
            # Create a CSV writer object
            writer = csv.writer(file)
            
            # --- MODIFICATION ---
            # Only write the header if the file is new
            if not file_exists:
                writer.writerow(['name', 'date_of_birth', 'date_of_death', 'age', 'UF'])
            
            # Loop through each 'pessoa' div found
            for person in people:
                name, dob, dod, age = "N/A", "N/A", "N/A", "N/A" # Default values

                try:
                    # --- Extract Name ---
                    name_tag = person.find('h2', class_='nome')
                    if name_tag:
                        label_tag = name_tag.find('div', class_='label')
                        if label_tag:
                            name = label_tag.text.strip()

                    # --- Extract Date of Birth ---
                    dob_tag = person.find('div', class_='data nascimento')
                    if dob_tag:
                        dob = dob_tag.text.strip()

                    # --- Extract Date of Death ---
                    dod_tag = person.find('div', class_='data falecimento')
                    if dod_tag:
                        dod = dod_tag.text.strip()

                    # --- Extract Age ---
                    # Find the first 'box-texto' which contains the age
                    age_box = person.find('div', class_='box-texto')
                    if age_box:
                        age_text_tag = age_box.find('div', class_='texto')
                        if age_text_tag:
                            # Use regex to find any digits following "Idade:"
                            age_match = re.search(r'Idade:\s*(\d+)', age_text_tag.get_text()) # Use .get_text() for robustness
                            if age_match:
                                age = age_match.group(1).strip()
                                
                    # --- MODIFICATION ---
                    # Create a tuple to check for existence
                    entry_tuple = (name, dob, dod)
                    
                    # Only write the row if it's not already in our set
                    if entry_tuple not in existing_entries:
                        writer.writerow([name, dob, dod, age, 'RS'])
                        existing_entries.add(entry_tuple) # Add to set to prevent duplicates from this run
                        new_entries_added += 1

                except Exception as e:
                    print(f"Error processing an entry: {e}. Skipping...")
                    # Optionally, you could write the partially extracted data or an error row
                    # writer.writerow([name, dob, dod, age, f"ERROR: {e}"])
            
        print(f"\nSuccessfully scraped data. Added {new_entries_added} new entries to {output_file}.")

    except requests.exceptions.HTTPError as errh:
        print(f"Http Error: {errh}")
    except requests.exceptions.ConnectionError as errc:
        print(f"Error Connecting: {errc}")
    except requests.exceptions.Timeout as errt:
        print(f"Timeout Error: {errt}")
    except requests.exceptions.RequestException as err:
        print(f"An unexpected error occurred: {err}")
    except Exception as e:
        print(f"An error occurred during file processing: {e}")


# --- Main execution ---
if __name__ == "__main__":
    # --- MODIFICATION ---
    # This is the new URL we must target
    TARGET_URL = "https://lformolo.com.br/site/ajax/obituario_listagem.php"
    OUTPUT_CSV = "obituaries.csv"
    scrape_obituaries(TARGET_URL, OUTPUT_CSV)