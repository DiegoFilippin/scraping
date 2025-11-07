import pandas as pd
import requests
from bs4 import BeautifulSoup
import re # Will use re to be safer with date extraction

# --- Configuration ---
INPUT_CSV = 'planosantacatarina_TODOS_OBITUARIOS_corrigido.csv'
OUTPUT_CSV = 'obituaries_processed_full.csv'
# ROWS_TO_TEST = 50 # We are processing the whole file now
# ---------------------

def process_row(row):
    """
    Scrapes a single link to find name, date of birth, and age.
    Returns a tuple (name, dob, age).
    """
    link = row['link']
    original_name = row['name']
    
    # Initialize values to return
    found_name = original_name
    found_dob = None
    found_age = None
    
    if pd.isna(link) or not link.strip():
        print(f"Skipping row {row.name}: No link provided.")
        return original_name, None, None

    print(f"Processing row {row.name}: {link}")
    
    try:
        # Set a user-agent to mimic a browser
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        r = requests.get(link, headers=headers, timeout=10)
        
        # Check for successful request
        if r.status_code != 200:
            print(f"  Error: Failed to fetch {link} (Status code: {r.status_code})")
            return original_name, None, None
            
        soup = BeautifulSoup(r.content, 'html.parser')
        
        # --- 1. Find Name ---
        page_wrapper = soup.find('div', class_='pagewrapper')
        if page_wrapper:
            h4s = page_wrapper.find_all('h4')
            if len(h4s) >= 2:
                # The second h4 is the name
                # name_from_page = h4s[1].get_text(strip=True) # Old line: Grabs all text
                
                # New logic: Get only the first text node, which should be the name
                name_from_page = ""
                if h4s[1].contents:
                    first_content = h4s[1].contents[0]
                    if isinstance(first_content, str): # Check if it's a text node
                        name_from_page = first_content.strip()

                # If the original name cell was empty and we found a name, use it
                if (pd.isna(original_name) or not str(original_name).strip()) and name_from_page:
                    found_name = name_from_page
                    print(f"  Found name: {found_name}")

        # --- 2. Find Date of Birth ---
        flex_div = soup.find('div', class_='flexdiv')
        if flex_div:
            # Find all spans with class 'bblue'
            bblue_spans = flex_div.find_all('span', class_='bblue')
            for span in bblue_spans:
                # Check for the specific image
                img_tag = span.find('img', src='dinamicPages/icons/estrela.png')
                if img_tag:
                    # The date is the text node directly following the image
                    # We can get all text and strip whitespace.
                    span_text = span.get_text(strip=True)
                    
                    # Regex to find a date pattern xx/xx/xxxx
                    date_match = re.search(r'\d{2}/\d{2}/\d{4}', span_text)
                    if date_match:
                        found_dob = date_match.group(0)
                        print(f"  Found DOB: {found_dob}")
                        break # Stop after finding the first one
        
        # --- 3. Find Age ---
        # Find the <p> tag with text "Idade"
        age_label = soup.find('p', class_='labelinformacao', text='Idade')
        if age_label:
            # Find the *next* sibling element that is a <p> tag
            age_content = age_label.find_next_sibling('p', class_='conteudoinformacao')
            if age_content:
                found_age = age_content.get_text(strip=True)
                print(f"  Found Age: {found_age}")

    except requests.RequestException as e:
        print(f"  Error: Request failed for {link}. {e}")
    except Exception as e:
        print(f"  Error: An unexpected error occurred while processing {link}. {e}")
        
    return found_name, found_dob, found_age

def main():
    try:
        # Load the dataframe
        df = pd.read_csv(INPUT_CSV)
        print(f"Successfully loaded {INPUT_CSV}. Total rows: {len(df)}")
    except FileNotFoundError:
        print(f"Error: The file '{INPUT_CSV}' was not found.")
        print("Please make sure the file is in the same directory as the script.")
        return
    except Exception as e:
        print(f"Error loading CSV: {e}")
        return
        
    # Select the first N rows for testing
    # df_test = df.head(ROWS_TO_TEST).copy() # Removed this line
    print(f"Processing all {len(df)} rows...") # Updated print message

    # Create the new columns
    df['date of birth'] = None # Use df instead of df_test
    df['age'] = None # Use df instead of df_test
    
    # Iterate over the test dataframe and apply the scraping function
    for index, row in df.iterrows(): # Use df instead of df_test
        name, dob, age = process_row(row)
        
        # Update the dataframe
        df.at[index, 'name'] = name # Use df instead of df_test
        df.at[index, 'date of birth'] = dob # Use df instead of df_test
        df.at[index, 'age'] = age # Use df instead of df_test

    # Save the result to a new CSV
    try:
        df.to_csv(OUTPUT_CSV, index=False, encoding='utf-8-sig') # Use df instead of df_test
        print(f"\nProcessing complete. Full results saved to '{OUTPUT_CSV}'.") # Updated print message
    except Exception as e:
        print(f"\nError saving to CSV: {e}")

if __name__ == "__main__":
    main()




