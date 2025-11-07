import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import time # Import time for a polite delay

def calculate_age(dob_str, dod_str):
    """Calculates age in years given date of birth and date of death strings."""
    try:
        # Parse dates in DD/MM/YYYY format
        dob = datetime.strptime(dob_str, '%d/%m/%Y')
        dod = datetime.strptime(dod_str, '%d/%m/%Y')

        # Calculate preliminary age
        age = dod.year - dob.year

        # Adjust age if the birthday hasn't happened yet in the year of death
        if (dod.month, dod.day) < (dob.month, dob.day):
            age -= 1
            
        return age
    except (ValueError, TypeError):
        # Handle cases where dates might be missing or in an unexpected format
        return None

# List to store all data from all pages
all_data = []

# Define the page range
start_page = 1
end_page = 323 # Inclusive

print(f"Starting scrape from page {start_page} to {end_page}...")

# Loop from page 1 to 323
for page_num in range(start_page, end_page + 1):
    
    url = f"https://cemiteriovertical.com.br/obituario/page/{page_num}/"
    print(f"Scraping page {page_num} of {end_page}: {url}")

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status() # Check for HTTP errors

        soup = BeautifulSoup(response.content, 'html.parser')

        # Find all list items with the class 'obituary__item'
        obituaries = soup.find_all('li', class_='obituary__item')

        # If a page has no obituaries, we can stop
        if not obituaries:
            print(f"No obituaries found on page {page_num}. Stopping.")
            break

        # Loop through each obituary item on the page
        for item in obituaries:
            name, dob, dod, age = None, None, None, None

            # Extract Name
            name_tag = item.find('h2', class_='obituary__title')
            if name_tag and name_tag.find('a'):
                name = name_tag.find('a').get_text(strip=True)

            # Extract Date of Birth
            dob_tag = item.find('div', class_='obituary__date--born')
            if dob_tag:
                dob = dob_tag.get_text(strip=True)

            # Extract Date of Death
            dod_tag = item.find('div', class_='obituary__date--dead')
            if dod_tag:
                dod = dod_tag.get_text(strip=True)

            # Calculate Age
            age = calculate_age(dob, dod)

            # Add all found data to our master list
            all_data.append({
                'name': name,
                'date_of_birth': dob,
                'date_of_death': dod,
                'age': age
            })
            
        # Add a small, polite delay between requests to avoid overloading the server
        time.sleep(0.5) 

    except requests.exceptions.RequestException as e:
        print(f"Error on page {page_num}: {e}. Skipping this page.")
        # Continue to the next page even if one fails
        continue

print("\nScraping complete.")

# --- Save all data to a single CSV file ---
if all_data:
    df_all = pd.DataFrame(all_data)
    
    # Save to CSV
    # encoding='utf-8-sig' ensures proper handling of special characters in Excel
    output_filename = 'all_obituaries.csv'
    df_all.to_csv(output_filename, index=False, encoding='utf-8-sig')
    
    print(f"Successfully saved {len(df_all)} records to '{output_filename}'")
else:
    print("No data was scraped.")