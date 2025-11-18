import requests
from bs4 import BeautifulSoup
import csv
import time
import os

def format_date(date_str):
    if not date_str or date_str == 'Not Found':
        return 'Not Found'

    month_map = {
        'Janeiro': '01', 'Fevereiro': '02', 'Março': '03', 'Abril': '04',
        'Maio': '05', 'Junho': '06', 'Julho': '07', 'Agosto': '08',
        'Setembro': '09', 'Outubro': '10', 'Novembro': '11', 'Dezembro': '12'
    }
    
    try:
        # Clean up the input string to remove extra invisible spaces
        date_str = date_str.strip()
        parts = date_str.split(' de ')
        if len(parts) == 3: 
            day = parts[0].zfill(2)
            month_name = parts[1].lower().capitalize()
            year = parts[2]
            month = month_map.get(month_name, '??')
            return f"{day}/{month}/{year}"
        else:
            return date_str
    except Exception as e:
        print(f"Error formatting date '{date_str}': {e}")
        return date_str

def scrape_obituaries():
    base_url = "https://gruposaojudastadeu.com.br/obituario/"
    newly_scraped_data = [] 
    consecutive_existing_count = 0 
    stop_scraping = False
    
    filename = 'obituaries.csv'
    seen = set()
    file_exists = os.path.exists(filename)
    
    # --- Load existing data ---
    print("--- LOADING EXISTING DATA ---")
    if file_exists:
        try:
            with open(filename, 'r', newline='', encoding='utf-8') as f:
                reader = csv.reader(f)
                try:
                    header = next(reader) 
                except StopIteration:
                    pass 
                
                for i, row in enumerate(reader):
                    if row: 
                        # CRITICAL: Strip whitespace from CSV data to ensure matches
                        cleaned_row = tuple(cell.strip() for cell in row)
                        # Add only the first 4 columns to the set to match the comparison logic
                        seen.add(cleaned_row[:4])
                        
                        # Print the first 3 rows loaded so you can see the format
                        if i < 3:
                            print(f"Loaded row sample: {repr(cleaned_row)}")

            print(f"Total unique records loaded: {len(seen)}")
            print("-----------------------------")
        except Exception as e:
            print(f"Error reading {filename}: {e}. Starting fresh.")
            file_exists = False
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }

    for page_num in range(1, 37):
        if stop_scraping:
            break
            
        page_url = f"{base_url}?jsf=jet-engine:obituario&pagenum={page_num}"
        print(f"\n--- Scraping Page {page_num} ---")
        
        try:
            response = requests.get(page_url, headers=headers, timeout=10)
            response.raise_for_status() 
            soup = BeautifulSoup(response.text, 'html.parser')
            listings = soup.find_all('div', class_='jet-listing-grid__item')
            
            if not listings:
                break 
                
            for item in listings:
                try:
                    link_tag = item.find('h3', class_='elementor-heading-title').find('a')
                    if not link_tag: continue

                    # .strip() removes spaces from the start/end immediately
                    name = link_tag.get_text(strip=True)
                    link = link_tag.get('href').strip()
                    
                    if not link: continue
                        
                    detail_response = requests.get(link, headers=headers, timeout=10)
                    detail_soup = BeautifulSoup(detail_response.text, 'html.parser')
                    
                    dob_tag = detail_soup.find('div', class_='elementor-element-d815934')
                    dob_text = dob_tag.find('h2', class_='elementor-heading-title').get_text(strip=True) if dob_tag else 'Not Found'
                    dob = format_date(dob_text)
                    
                    dod_tag = detail_soup.find('div', class_='elementor-element-3942497')
                    dod_text = dod_tag.find('span', class_='elementor-heading-title').get_text(strip=True) if dod_tag else 'Not Found'
                    dod = format_date(dod_text)
                    
                    # Create the row to check
                    current_row_data = [name, link, dob, dod, 'SC']
                    row_tuple = tuple(current_row_data[:4])
                    
                    # --- DEBUGGING LOGIC ---
                    is_match = row_tuple in seen
                    
                    if is_match:
                        consecutive_existing_count += 1
                        print(f"[MATCH] Row found in CSV. Count: {consecutive_existing_count}/20")
                        # print(f"   Data: {repr(row_tuple)}") # Uncomment to see matched data
                    else:
                        consecutive_existing_count = 0
                        print(f"[NEW]   Found new record. Resetting count.")
                        print(f"   Scraped: {repr(row_tuple)}")
                        # If you suspect it SHOULD match, look at this output carefully
                        # and compare it to the 'Loaded row sample' printed at the start.

                    if not is_match:
                        newly_scraped_data.append(current_row_data)
                        seen.add(row_tuple)
                    
                    if consecutive_existing_count >= 20:
                        print("\n!!! STOPPING !!! 20 consecutive duplicates found.")
                        stop_scraping = True
                        break 
                    
                except Exception as e:
                    print(f"Error processing item: {e}")
            
            time.sleep(1) 

        except requests.RequestException as e:
            print(f"Error: {e}")
            break 
            
    print(f"\nScraping finished. Found {len(newly_scraped_data)} new unique records.")

    if newly_scraped_data:
        mode = 'a' if file_exists else 'w'
        with open(filename, mode, newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(['Name', 'Link', 'Date of Birth', 'Date of Death', 'UF'])
            writer.writerows(newly_scraped_data)
            print("Saved new records.")
    else:
        print("No new records to save.")

if __name__ == "__main__":
    scrape_obituaries()