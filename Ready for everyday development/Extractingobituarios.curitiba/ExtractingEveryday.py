import requests
from bs4 import BeautifulSoup
import csv
import os

# --- Configuration ---
URL = "https://obituarios.curitiba.pr.gov.br/publico/falecimentos.aspx"
CSV_FILE = "obituaries.csv"
# Define the columns we want to save
HEADERS = ['Nome', 'Data do Falecimento', 'Idade', 'Nome do Pai', 'Nome da Mãe', 'UF']
# --- End Configuration ---

def get_existing_names(csv_file):
    """Reads the CSV file and returns a set of all names already saved."""
    names = set()
    if not os.path.exists(csv_file):
        return names  # Return an empty set if the file doesn't exist

    try:
        with open(csv_file, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            try:
                # Find the 'Nome' column index
                header = next(reader)
                name_index = header.index('Nome')
            except (StopIteration, ValueError):
                # File is empty or header is missing
                return names
                
            # Add all existing names to the set
            for row in reader:
                if len(row) > name_index:
                    names.add(row[name_index])
    except Exception as e:
        print(f"Error reading {csv_file}: {e}")
        
    return names

def format_brazilian_date(date_str):
    """
    Converts a date string like 'domingo, 2 de novembro de 2025'
    to '2/11/2025'.
    """
    meses = {
        'janeiro': '1', 'fevereiro': '2', 'março': '3', 'abril': '4',
        'maio': '5', 'junho': '6', 'julho': '7', 'agosto': '8',
        'setembro': '9', 'outubro': '10', 'novembro': '11', 'desembro': '12'
    }
    
    try:
        parts = date_str.split()
        # parts will be like: ['domingo,', '2', 'de', 'novembro', 'de', '2025']
        day = parts[1]
        month_name = parts[3]
        year = parts[5]
        
        month_num = meses.get(month_name.lower())
        
        if month_num:
            return f"{day}/{month_num}/{year}"
        else:
            return date_str  # Return original if month not found
    except Exception:
        return date_str  # Return original string on any error

def format_age(age_str):
    """Converts '65 ano(s)' or '16 hora(s)' to '65' or '16'."""
    try:
        return age_str.split(' ')[0]
    except Exception:
        return age_str

def scrape_obituaries():
    """
    Scrapes the website and returns a list of dictionaries,
    with each dictionary representing one person.
    """
    print(f"Scraping data from {URL}...")
    try:
        response = requests.get(URL, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()  # Raise an error for bad responses
    except requests.RequestException as e:
        print(f"Error fetching URL: {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    
    # Find the main content div
    content_div = soup.find('div', class_='pagina_geral')
    if not content_div:
        print("Could not find the main content div (class='pagina_geral').")
        return []

    # Find the table *within* that div
    table = content_div.find('table')
    if not table:
        print("Found the content div, but could not find the table inside it.")
        return []

    # Find all 'tr' tags with class 'item' *directly within the table*.
    person_entry_rows = table.find_all('tr', class_='item')
    
    all_people_data = []

    for item_row in person_entry_rows:
        person = {}
        
        # 1. Get the Name from the entry row
        try:
            person['Nome'] = item_row.find_all('td')[1].get_text(strip=True)
        except (IndexError, AttributeError):
            continue # Skip if name not found

        # 2. Loop through the subsequent rows for this person's data
        current_row = item_row.find_next_sibling('tr')
        
        while current_row:
            # Stop when we hit the next person or the <hr> divider
            if current_row.get('class') == ['item'] or current_row.find('hr'):
                break

            # Get the key-value pair from the row's <td> tags
            cells = current_row.find_all('td')
            if len(cells) == 2:
                key = cells[0].get_text(strip=True).replace(':', '')
                value = cells[1].get_text(strip=True)
                
                # 3. Check if this is data we want and format it
                if key == 'Data do Falecimento':
                    person['Data do Falecimento'] = format_brazilian_date(value)
                elif key == 'Idade':
                    person['Idade'] = format_age(value)
                elif key == 'Nome do Pai':
                    person['Nome do Pai'] = value
                elif key == 'Nome da Mãe':
                    person['Nome da Mãe'] = value

            current_row = current_row.find_next_sibling('tr')
        
        all_people_data.append(person)

    print(f"Scraped {len(all_people_data)} entries from the page.")
    return all_people_data


def main():
    # 1. Get names that are already in the CSV
    existing_names = get_existing_names(CSV_FILE)
    print(f"Found {len(existing_names)} names already in {CSV_FILE}.")

    # 2. Scrape the website
    scraped_people = scrape_obituaries()
    if not scraped_people:
        print("No data scraped. Exiting.")
        return

    # 3. Filter for new entries AND count duplicates
    new_entries = []
    duplicate_count = 0
    
    for person in scraped_people:
        name = person.get('Nome')
        if not name:
            continue  # Skip entry if no name
            
        # Check if the name is already in our set of existing names
        if name in existing_names:
            duplicate_count += 1
        else:
            # This is a new name. Add to list and also to our 'existing_names'
            # set so we don't add the same person twice *in this same run*.
            person['UF'] = 'PR'  # Add state
            new_entries.append(person)
            existing_names.add(name) # Prevents duplicates from the *same scrape*

    print("--- Scraping Report ---")
    print(f"Total entries found on page: {len(scraped_people)}")
    print(f"New entries to be added:     {len(new_entries)}")
    print(f"Duplicate entries found:   {duplicate_count}")
    print("-----------------------")

    # 4. Save new entries to the CSV
    if not new_entries:
        print("No new entries to add.")
    else:
        print(f"Adding {len(new_entries)} new entries to {CSV_FILE}...")
        file_exists = os.path.exists(CSV_FILE)
        
        try:
            with open(CSV_FILE, 'a', newline='', encoding='utf-8') as f:
                # Use DictWriter to easily write rows from our dictionaries
                writer = csv.DictWriter(f, fieldnames=HEADERS, extrasaction='ignore')
                
                # Write header only if the file is new
                if not file_exists:
                    writer.writeheader()
                    
                # Write all the new entries
                writer.writerows(new_entries)
                
            print("Successfully saved new entries.")
        except IOError as e:
            print(f"Error writing to {CSV_FILE}: {e}")

    # 5. Check your "stop" condition
    if duplicate_count >= 20:
        print(f"\nSTOP CONDITION MET: Found {duplicate_count} duplicates, which is 20 or more.")
        print("Note: This check is for the *single page* scraped during this run.")
    else:
        print(f"\nStop condition not met (found {duplicate_count} duplicates).")


# Run the main script
if __name__ == "__main__":
    main()