import requests
from bs4 import BeautifulSoup
import csv
import time
import os

def get_existing_names(csv_filename):
    """
    Reads an existing CSV file and returns a set of names.
    If the file doesn't exist, it creates it with headers and returns an empty set.
    """
    existing_names = set()
    
    try:
        # Try to open the file in read mode
        with open(csv_filename, 'r', newline='', encoding='utf-8') as csvfile:
            reader = csv.reader(csvfile)
            try:
                # Skip header
                header = next(reader)
                if header[0] != "Nome":
                    print("Warning: CSV file has incorrect header.")
            except StopIteration:
                # File is empty (e.g., just created)
                pass
            
            # Read all existing names into the set
            for row in reader:
                if row: # Ensure row is not empty
                    existing_names.add(row[0])
                    
    except FileNotFoundError:
        print(f"'{csv_filename}' not found. A new file will be created.")
        try:
            # Create the file and write the header
            with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(["Nome", "Idade", "Falecimento", "UF"])
        except IOError as e:
            print(f"Error: Could not create file {csv_filename}. {e}")
            
    return existing_names

def scrape_obituaries():
    """
    Scrapes obituaries, stopping after finding 20 names that are already
    in the CSV file. Appends new findings to the CSV.
    """
    
    # Base URL for the pages
    base_url = "https://crematoriovaledosol.com.br/obituario.php?p="
    
    # Output CSV file name
    csv_filename = "obituaries.csv"
    
    # Get names that are already in our CSV
    existing_names = get_existing_names(csv_filename)
    print(f"Loaded {len(existing_names)} existing names from '{csv_filename}'.")
    
    # List to hold *new* data to be appended
    new_entries = []

    # --- Loop variables ---
    page_num = 1
    duplicate_count = 0
    stop_threshold = 20
    consecutive_empty_pages = 0
    max_consecutive_empty = 5 # Safety break

    print(f"Starting scrape. Will stop after finding {stop_threshold} existing names.")

    try:
        while duplicate_count < stop_threshold:
            page_url = f"{base_url}{page_num}"
            print(f"Scraping page {page_num}... (Duplicates found: {duplicate_count}/{stop_threshold})")
            
            try:
                # Fetch the page content
                response = requests.get(page_url, timeout=10)
                response.raise_for_status()  # Check for HTTP errors
                
                # Parse the HTML content
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Find the main table
                table = soup.find('table', {'name': 'obituario'})
                
                if not table:
                    print(f"  - No table found on page {page_num}.")
                    consecutive_empty_pages += 1
                    if consecutive_empty_pages >= max_consecutive_empty:
                        print(f"Stopping: Found {max_consecutive_empty} consecutive empty pages.")
                        break
                    page_num += 1
                    continue
                    
                # Find all rows (<tr>) in the table, skip the first (header) row
                rows = table.find_all('tr')[1:]
                
                if not rows:
                    print(f"  - No data rows found on page {page_num}.")
                    consecutive_empty_pages += 1
                    if consecutive_empty_pages >= max_consecutive_empty:
                        print(f"Stopping: Found {max_consecutive_empty} consecutive empty pages.")
                        break
                    page_num += 1
                    continue
                
                # If we found data, reset the empty page counter
                consecutive_empty_pages = 0
                    
                # Process each row
                for row in rows:
                    # Find the <td> with class="nome"
                    nome_td = row.find('td', class_='nome')
                    
                    if nome_td:
                        # Initialize variables
                        nome = ""
                        idade = ""
                        falecimento = ""
                        
                        # Extract the name from the <h3> tag
                        name_tag = nome_td.find('h3')
                        if name_tag:
                            nome = name_tag.text.strip()
                        
                        if not nome:
                            continue # Skip row if no name is found

                        # Extract details from the <li> tags
                        list_items = nome_td.find_all('li')
                        for item in list_items:
                            item_text = item.text.strip()
                            if item_text.startswith("Idade:"):
                                idade = item_text.split(":")[-1].strip()
                            elif item_text.startswith("Falecimento:"):
                                falecimento = item_text.split(":")[-1].strip()
                        
                        # --- Check if name is new or a duplicate ---
                        if nome in existing_names:
                            duplicate_count += 1
                        else:
                            # This is a new name
                            print(f"  - Found new entry: {nome}")
                            # Add to our list of new entries
                            new_entries.append([nome, idade, falecimento, 'SC'])
                            # Add to the set to avoid double-adding in this *same run*
                            existing_names.add(nome)
                        
                        # Check if we hit the stop condition *inside* the loop
                        if duplicate_count >= stop_threshold:
                            break
                
                # If we broke from the inner loop, break from the outer too
                if duplicate_count >= stop_threshold:
                    print(f"\nReached duplicate threshold of {stop_threshold}. Stopping scrape.")
                    break
                        
            except requests.exceptions.RequestException as e:
                print(f"  - Error fetching page {page_num}: {e}")
                consecutive_empty_pages += 1
                if consecutive_empty_pages >= max_consecutive_empty:
                    print(f"Stopping: {max_consecutive_empty} consecutive errors.")
                    break
            except Exception as e:
                print(f"  - Error parsing page {page_num}: {e}")
            
            # Go to the next page
            page_num += 1
            
            # Add a small delay to be respectful to the server
            time.sleep(0.5)

    except Exception as e:
        print(f"An unexpected error occurred during scraping: {e}")

    # --- Append new entries to the CSV file ---
    if new_entries:
        print(f"\nFound {len(new_entries)} new entries. Appending to '{csv_filename}'...")
        try:
            with open(csv_filename, 'a', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerows(new_entries)
            print("Successfully appended new entries.")
        except IOError as e:
            print(f"Error: Could not append to file {csv_filename}. {e}")
    else:
        print("\nNo new entries found to add.")

    print("\nScraping completed.")
    print(f"Data in '{csv_filename}' is up to date.")

if __name__ == "__main__":
    # To run this script, you need to install 'requests' and 'beautifulsoup4'
    # You can install them using pip:
    # pip install requests
    # pip install beautifulsoup4
    
    scrape_obituaries()