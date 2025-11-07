import requests
from bs4 import BeautifulSoup
import pandas as pd # Used to save the data to a CSV file
import time

def scrape_obituaries():
    """
    Scrapes all obituaries from page 1 to 538 of jardimdemesquita.com.br
    and saves the name and date to a CSV file.
    """
    
    base_url = "https://www.jardimdemesquita.com.br/obituarios/page/"
    total_pages = 538
    all_data = []

    print(f"Starting scrape for {total_pages} pages...")

    for page_num in range(1, total_pages + 1):
        # Construct the URL for the current page
        current_url = f"{base_url}{page_num}/"
        
        print(f"Processing: {current_url}")

        try:
            # Fetch the page content
            response = requests.get(current_url, timeout=10)
            
            # Check if the request was successful
            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Find all obituary boxes on the page
                # Using "inner-our-obituaries-box" as the main container for each person
                obituary_boxes = soup.find_all('div', class_='inner-our-obituaries-box')

                if not obituary_boxes:
                    print(f"  -> No obituaries found on page {page_num}. May be the end.")
                    break # Stop if a page has no data

                # Extract data from each box
                for box in obituary_boxes:
                    name = "N/A"
                    date = "N/A"

                    # 1. Get the Name
                    name_tag = box.find('h3', class_='media-heading')
                    if name_tag:
                        name = name_tag.text.strip()

                    # 2. Get the Date
                    # The date is inside <span class="data"> -> <span class="roboto">
                    date_container = box.find('span', class_='data')
                    if date_container:
                        date_tag = date_container.find('span', class_='roboto')
                        if date_tag:
                            date = date_tag.text.strip()
                    
                    # Add the found data to our list
                    all_data.append({
                        "Name": name,
                        "Date": date
                    })

            else:
                print(f"  -> Failed to retrieve page {page_num}. Status code: {response.status_code}")

            # Be polite to the server by waiting a moment between requests
            time.sleep(0.25) # 250 milliseconds

        except requests.RequestException as e:
            print(f"  -> Error on page {page_num}: {e}")
            continue # Skip to the next page

    print("\nScraping complete.")

    # Save the data to a CSV file
    if all_data:
        df = pd.DataFrame(all_data)
        df.to_csv("obituarios_jardimdemesquita.csv", index=False, encoding='utf-8')
        print(f"Successfully saved {len(all_data)} records to obituarios_jardimdemesquita.csv")
    else:
        print("No data was extracted.")

# Run the scraper
if __name__ == "__main__":
    scrape_obituaries()