import requests
import csv
from bs4 import BeautifulSoup
import re # Import regex for more robust age extraction

def scrape_obituaries(url, output_file):
    """
    Scrapes obituary information from the given URL and saves it to a CSV file.

    Args:
        url (str): The URL of the website to scrape.
        output_file (str): The name of the CSV file to create.
    """
    
    # Set a User-Agent header to mimic a real browser
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    print(f"Attempting to fetch data from {url}...")
    
    try:
        # Send a GET request to the URL
        response = requests.get(url, headers=headers)
        # Raise an exception if the request was unsuccessful
        response.raise_for_status()
        
        print("Successfully fetched data. Parsing HTML...")

        # Parse the HTML content of the page
        soup = BeautifulSoup(response.content, 'html.parser')

        # Find all 'div' elements with the class 'pessoa'
        people = soup.find_all('div', class_='pessoa')

        if not people:
            print("No entries found with the class 'pessoa'. The website structure might have changed.")
            return

        print(f"Found {len(people)} entries. Preparing to write to {output_file}...")

        # Open the output CSV file for writing
        with open(output_file, mode='w', newline='', encoding='utf-8') as file:
            # Create a CSV writer object
            writer = csv.writer(file)
            
            # Write the header row
            writer.writerow(['name', 'date_of_birth', 'date_of_death', 'age'])
            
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
                            age_match = re.search(r'Idade:\s*(\d+)', age_text_tag.text)
                            if age_match:
                                age = age_match.group(1).strip()
                                
                    # Write the extracted data as a new row in the CSV
                    writer.writerow([name, dob, dod, age])

                except Exception as e:
                    print(f"Error processing an entry: {e}. Skipping...")
                    # Optionally, you could write the partially extracted data or an error row
                    # writer.writerow([name, dob, dod, age, f"ERROR: {e}"])
            
        print(f"\nSuccessfully scraped data and saved to {output_file}.")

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
    TARGET_URL = "https://lformolo.com.br/obituario/ver-tudo"
    OUTPUT_CSV = "obituaries.csv"
    scrape_obituaries(TARGET_URL, OUTPUT_CSV)