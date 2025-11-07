import requests
from bs4 import BeautifulSoup
import csv
import re # Import regex for more flexible text matching
import time # Import time for logging

def scrape_obituaries(url, output_file):
    """
    Scrapes obituary data from the specified URL and saves it to a CSV file.

    Args:
        url (str): The URL of the website to scrape.
        output_file (str): The name of the CSV file to create.
    """
    
    # Headers to mimic a real browser visit
    http_headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    scraped_data = []
    csv_headers = ['name', 'idade', 'data_do_falecimento']

    print(f"Attempting to fetch data from {url}...")

    try:
        # Make the HTTP request
        response = requests.get(url, headers=http_headers)
        # Raise an exception for bad status codes (like 404 or 500)
        response.raise_for_status() 
        
        # ADDED LOG to show download size
        print(f"Website fetched successfully. Download size: {len(response.content) / (1024 * 1024):.2f} MB.")
        print("Parsing HTML with 'lxml' (this may still take a moment)...")
        start_parse_time = time.time() # Add timer

        # Parse the HTML content
        # CHANGED 'html.parser' to 'lxml' for much faster parsing
        soup = BeautifulSoup(response.content, 'lxml') 
        
        print(f"HTML parsing complete. Took {time.time() - start_parse_time:.2f} seconds.")
        print("Finding all 'obitos' entries... (This may take a moment on a large page)")
        
        # Find all <div> tags with the class "obitos"
        start_find_time = time.time()
        obituaries = soup.find_all('div', class_='obitos')
        print(f"Find all 'obitos' complete. Took {time.time() - start_find_time:.2f} seconds.")
        
        if not obituaries:
            print("No entries found with class 'obitos'.")
            return

        print(f"Found {len(obituaries)} obituary entries. Extracting data...")
        total_entries = len(obituaries)

        # Loop through each found obituary entry
        for i, entry in enumerate(obituaries):
            name = 'N/A'
            idade = 'N/A'
            data_falecimento = 'N/A'

            try:
                # Log progress
                if (i + 1) % 20 == 0 or i == 0: # Log every 20 entries or the first one
                    print(f"Processing entry {i + 1} / {total_entries}...")
            
                # 1. Extract Name
                h2_tag = entry.find('h2', class_='tittle')
                if h2_tag:
                    # .text will get all text nodes, and .strip() removes whitespace
                    name = h2_tag.text.strip()
                
                # 2. Extract Idade (Age)
                # We find the <b> tag that contains "Idade:"
                # re.compile makes the search robust to extra whitespace
                b_idade_tag = entry.find('b', string=re.compile(r'Idade:'))
                if b_idade_tag:
                    # The full text is in the parent <span> tag
                    full_text = b_idade_tag.parent.text # "Idade: 88 Anos"
                    # Split only on the first colon
                    idade_part = full_text.split(':', 1)[-1].strip() # "88 Anos"
                    # Split by space and take the first part (the number)
                    idade = idade_part.split(' ')[0] # "88"

                # 3. Extract Data do Falecimento (Date of Death)
                b_data_tag = entry.find('b', string=re.compile(r'Data do Falecimento:'))
                if b_data_tag:
                    # Same logic as above
                    full_text = b_data_tag.parent.text # "Data do Falecimento: 05/11/2025 às 22:30"
                    # Split only on the first colon (the '1' is the new part)
                    data_part = full_text.split(':', 1)[-1].strip() # "05/11/2025 às 22:30"
                    data_falecimento = data_part.split(' ')[0] # "05/11/2025"
                
                # Add the extracted data as a list to our main list
                scraped_data.append([name, idade, data_falecimento])

            except Exception as e:
                print(f"Error parsing an entry (Index: {i}, Name: {name}): {e}")
                # Append default values if parsing this specific entry fails
                scraped_data.append([name, idade, data_falecimento])

        # After the loop, write all data to the CSV file
        print(f"Writing {len(scraped_data)} entries to {output_file}...")
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write the header row
            writer.writerow(csv_headers)
            # Write all the data rows
            writer.writerows(scraped_data)
        
        print(f"Scraping complete! Data saved to {output_file}.")

    except requests.exceptions.RequestException as e:
        print(f"Error fetching the website: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

# --- Main execution ---
if __name__ == "__main__":
    TARGET_URL = 'https://obituarioriomafra.com.br/TODOS-OBITOS' # <-- UPDATED URL
    OUTPUT_CSV_FILE = 'obituarios.csv'
    scrape_obituaries(TARGET_URL, OUTPUT_CSV_FILE)