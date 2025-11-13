import requests
from bs4 import BeautifulSoup
import csv
import time

def format_date(date_str):
    """
    Converts a Portuguese date string into DD/MM/YYYY format.
    Example: "29 de Março de 1987" -> "29/03/1987"
    """
    if not date_str or date_str == 'Not Found':
        return 'Not Found'

    # Mapping of Portuguese months to numbers
    month_map = {
        'Janeiro': '01', 'Fevereiro': '02', 'Março': '03', 'Abril': '04',
        'Maio': '05', 'Junho': '06', 'Julho': '07', 'Agosto': '08',
        'Setembro': '09', 'Outubro': '10', 'Novembro': '11', 'Dezembro': '12'
    }
    
    try:
        # Split the string by " de "
        parts = date_str.split(' de ')
        if len(parts) == 3: # Expected format: "Day de Month de Year"
            day = parts[0].zfill(2) # Pad day with zero if needed
            month_name = parts[1].lower().capitalize()
            year = parts[2]
            
            # Get the month number from the map
            month = month_map.get(month_name, '??') # '??' if month not found
            
            return f"{day}/{month}/{year}"
        else:
            return date_str # Return original string if format is unexpected
    except Exception as e:
        print(f"Error formatting date '{date_str}': {e}")
        return date_str # Return original on any error

def scrape_obituaries():
    """
    Main scraping function.
    """
    base_url = "https://gruposaojudastadeu.com.br/obituario/"
    all_data = []
    consecutive_duplicate_count = 0
    last_row_data = None
    stop_scraping = False
    
    # Standard headers to mimic a browser
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }

    # Loop from page 1 to 36
    for page_num in range(1, 37):
        if stop_scraping:
            break
            
        page_url = f"{base_url}?jsf=jet-engine:obituario&pagenum={page_num}"
        print(f"Scraping page {page_num}...")
        
        try:
            # Get the main listing page
            response = requests.get(page_url, headers=headers, timeout=10)
            response.raise_for_status() # Raise an error for bad responses
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find all person listings on the page
            listings = soup.find_all('div', class_='jet-listing-grid__item')
            
            if not listings:
                print(f"No listings found on page {page_num}. Stopping.")
                break # Stop if a page has no listings
                
            for item in listings:
                try:
                    # Find the <a> tag containing the name and link
                    link_tag = item.find('h3', class_='elementor-heading-title').find('a')
                    if not link_tag:
                        continue

                    name = link_tag.get_text(strip=True)
                    link = link_tag.get('href')
                    
                    if not link:
                        continue
                        
                    # Visit the person's detail page
                    detail_response = requests.get(link, headers=headers, timeout=10)
                    detail_response.raise_for_status()
                    detail_soup = BeautifulSoup(detail_response.text, 'html.parser')
                    
                    # --- Extract Date of Birth ---
                    dob_tag = detail_soup.find('div', class_='elementor-element-d815934')
                    dob_text = 'Not Found'
                    if dob_tag:
                        dob_heading = dob_tag.find('h2', class_='elementor-heading-title')
                        if dob_heading:
                            dob_text = dob_heading.get_text(strip=True)
                    
                    dob = format_date(dob_text)
                    
                    # --- Extract Date of Death ---
                    dod_tag = detail_soup.find('div', class_='elementor-element-3942497')
                    dod_text = 'Not Found'
                    if dod_tag:
                        dod_heading = dod_tag.find('span', class_='elementor-heading-title')
                        if dod_heading:
                            dod_text = dod_heading.get_text(strip=True)
                    
                    dod = format_date(dod_text)
                    
                    # --- Store and check for duplicates ---
                    current_row_data = [name, link, dob, dod]
                    
                    if current_row_data == last_row_data:
                        consecutive_duplicate_count += 1
                    else:
                        consecutive_duplicate_count = 0 # Reset count
                        last_row_data = current_row_data
                        
                    if consecutive_duplicate_count >= 20:
                        print("Stopping: 20 consecutive duplicate rows encountered.")
                        stop_scraping = True
                        break # Exit inner loop
                    
                    # Add data to our main list
                    all_data.append(current_row_data)
                    
                    # Be polite to the server, wait half a second
                    time.sleep(0.5) 
                    
                except Exception as e:
                    print(f"Error processing item: {e}")
            
            # Be polite between pages
            time.sleep(1) 

        except requests.RequestException as e:
            print(f"Error fetching page {page_num} ({page_url}): {e}")
            break # Stop on network error
            
    print("\nScraping finished. Now processing and removing duplicates...")

    # --- Deduplication ---
    unique_data = []
    seen = set()
    
    for row in all_data:
        # Convert list to tuple to make it hashable for the set
        row_tuple = tuple(row)
        if row_tuple not in seen:
            unique_data.append(row)
            seen.add(row_tuple)
            
    print(f"Found {len(all_data)} total records, {len(unique_data)} are unique.")
    
    # --- Save to CSV ---
    filename = 'obituario_saojudastadeu.csv'
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write header
            writer.writerow(['Name', 'Link', 'Date of Birth', 'Date of Death'])
            # Write all unique data
            writer.writerows(unique_data)
        
        print(f"\nSuccessfully saved {len(unique_data)} unique records to {filename}")
        
    except IOError as e:
        print(f"Error writing to CSV file {filename}: {e}")

if __name__ == "__main__":
    scrape_obituaries()