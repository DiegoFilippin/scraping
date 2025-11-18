import requests
from bs4 import BeautifulSoup
import pandas as pd
import os

def scrape_obituaries():
    url = "https://rc.fm.br/web/page_obituarios/?url=page_obituarios/&pg=1"
    csv_file = "obituaries.csv"
    
    # 1. Request the page
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching the URL: {e}")
        return

    # 2. Parse the HTML
    soup = BeautifulSoup(response.content, 'html.parser')
    
    # Find all card containers
    # Based on your snippet, the main container for a person is the "card horizontal" div
    cards = soup.find_all('div', class_='card horizontal')
    
    new_data = []

    print(f"Found {len(cards)} entries on the page. Processing...")

    for card in cards:
        try:
            # --- Extract Name ---
            # Target: <div class="row"><a><strong>... text ...</strong></a></div>
            # We get text from 'strong' and strip whitespace. 
            name_tag = card.find('strong')
            if name_tag:
                name = name_tag.get_text(strip=True)
            else:
                name = "Unknown"

            # --- Extract Age, Time, Date ---
            # Target: <div class="col s12 m3">
            meta_div = card.find('div', class_='col s12 m3')
            
            age = "N/A"
            death_time = "N/A"
            death_date = "N/A"

            if meta_div:
                paragraphs = meta_div.find_all('p')
                
                # First <p> is Age: <small>Idade</small><br>48 anos</p>
                if len(paragraphs) > 0:
                    # get_text usually returns "Idade48 anos", we remove "Idade" and "anos"
                    raw_age = paragraphs[0].get_text(strip=True)
                    age = raw_age.replace('Idade', '').replace('anos', '').strip()

                # Second <p> is Time/Date: <small>Hora da Morte</small><br>17:35:00 11/11/2025</p>
                if len(paragraphs) > 1:
                    raw_datetime = paragraphs[1].get_text(strip=True)
                    # Remove the label
                    clean_datetime = raw_datetime.replace('Hora da Morte', '').strip()
                    
                    # Split by space to get Time and Date (e.g., "17:35:00 11/11/2025")
                    parts = clean_datetime.split(' ')
                    if len(parts) >= 1:
                        death_time = parts[0]
                    if len(parts) >= 2:
                        death_date = parts[1]

            # Append to list
            new_data.append({
                'name': name,
                'age': age,
                'time_of_death': death_time,
                'date_of_death': death_date,
                'UF': 'SC'
            })
            
        except Exception as e:
            print(f"Error processing a card: {e}")
            continue

    # 3. Handle Data and Duplicates with Pandas
    if not new_data:
        print("No data extracted.")
        return

    df_new = pd.DataFrame(new_data)

    # Check if CSV exists to load existing data
    if os.path.exists(csv_file):
        df_existing = pd.read_csv(csv_file)
        print(f"Loaded {len(df_existing)} existing records.")
        
        # Combine existing and new data
        df_combined = pd.concat([df_existing, df_new])
        
        # Drop duplicates
        # We check subsets to ensure we don't add the same person with the same death date again
        # keep='first' keeps the old record (or the first occurrence)
        initial_count = len(df_combined)
        df_final = df_combined.drop_duplicates(subset=['name', 'date_of_death', 'time_of_death'], keep='first')
        final_count = len(df_final)
        
        new_records_count = final_count - len(df_existing)
        print(f"Added {new_records_count} new unique records.")
        
    else:
        df_final = df_new
        print(f"Created new CSV with {len(df_final)} records.")

    # 4. Save to CSV
    # index=False prevents pandas from adding a row number column 0,1,2...
    df_final.to_csv(csv_file, index=False, encoding='utf-8-sig')
    print("Data saved successfully to 'obituarios.csv'")

if __name__ == "__main__":
    scrape_obituaries()