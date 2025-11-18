import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import os  # <<< MODIFIED >>> Added 'os' to check if file exists

def load_existing_names(csv_file):
    """
    Loads all names from the 'falecido' column (column 0) into a set
    for fast duplicate checking.
    """
    existing_names = set()
    try:
        with open(csv_file, mode='r', newline='', encoding='utf-8') as file:
            reader = csv.reader(file)
            header = next(reader)  # Read and skip the header
            for row in reader:
                if row:  # Ensure row is not empty
                    existing_names.add(row[0])  # Add the name
    except FileNotFoundError:
        print(f"'{csv_file}' not found. A new file will be created.")
    except StopIteration:
        # This handles the case where the file exists but is empty (no header)
        print(f"'{csv_file}' is empty. A new file will be created/populated.")
    except Exception as e:
        print(f"Error reading existing CSV '{csv_file}': {e}")
    
    return existing_names

def scrape_obituaries_fixed():
    """
    Scrapes obituary information from the São José dos Pinhais website,
    appends new data to a CSV file, and stops if 20 duplicates are found.
    """
    
    url = "https://notasfalecimento.sjp.pr.gov.br/servicos/notasfalecimento/nota_falecimento.php"
    output_csv = "obituaries.csv"
    
    # <<< MODIFIED >>> Set your stop condition
    STOP_THRESHOLD = 20
    
    try:
        # <<< MODIFIED >>> Check if file exists to decide on writing header
        file_exists = os.path.exists(output_csv)
        
        # <<< MODIFIED >>> Load existing names for duplicate checking
        existing_names = load_existing_names(output_csv)
        print(f"Loaded {len(existing_names)} existing records.")
        
        # 1. Fetch the webpage content
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36'
        }
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        
        # 2. Parse the HTML
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 3. Find the data table
        header = soup.find('h1', string='Notas de Falecimento')
        if not header:
            print("Error: Could not find the 'Notas de Falecimento' header.")
            return

        data_table = header.find_parent('table')
        if not data_table:
            print("Error: Found the header but could not find its parent table.")
            return

        # 4. Find all data rows
        all_rows = data_table.find_all('tr')
        if len(all_rows) <= 1:
            print("No data rows found in the table.")
            return
        
        data_rows = all_rows[1:]  # Skip header row
        print(f"Found {len(data_rows)} total data rows. Processing...")

        # 5. Prepare the CSV file
        # <<< MODIFIED >>> Open in 'a' (append) mode
        with open(output_csv, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            
            # <<< MODIFIED >>> Only write header if the file is new
            if not file_exists or len(existing_names) == 0:
                writer.writerow(['falecido', 'nome_mae', 'nome_pai', 'idade', 'data_de_falecimento', 'UF'])
                print("Wrote CSV header.")
            
            # 6. Iterate through the rows in blocks of 11
            new_records_added = 0
            duplicate_count = 0  # <<< MODIFIED >>>
            
            for i in range(0, len(data_rows), 11):
                person_rows = data_rows[i : i + 11]
                
                if len(person_rows) < 11:
                    print(f"Found incomplete block at index {i}. Stopping.")
                    break
                    
                try:
                    # 7. Extract just the name first for checking
                    falecido = person_rows[0].find_all('td')[1].text.strip()
                    
                    # <<< --- NEW DUPLICATE CHECK LOGIC --- >>>
                    if falecido in existing_names:
                        duplicate_count += 1
                        print(f"Found existing record: {falecido} ({duplicate_count}/{STOP_THRESHOLD})")
                        
                        if duplicate_count >= STOP_THRESHOLD:
                            print(f"\nReached duplicate threshold of {STOP_THRESHOLD}. Stopping scrape.")
                            break  # This breaks out of the main 'for' loop
                    else:
                        # This is a new record, process and write it
                        nome_mae = person_rows[1].find_all('td')[1].text.strip()
                        nome_pai = person_rows[2].find_all('td')[1].text.strip()
                        idade_raw = person_rows[3].find_all('td')[1].text.strip()
                        data_falecimento = person_rows[5].find_all('td')[1].text.strip()
                        
                        # 8. Process the 'idade' field
                        age_match = re.search(r'^\d+', idade_raw)
                        idade = age_match.group(0) if age_match else "Não informado"
                        
                        # 9. Write the data to the CSV
                        writer.writerow([falecido, nome_mae, nome_pai, idade, data_falecimento, 'PR'])
                        
                        # 10. Add to our sets to avoid duplicates *within the same run*
                        existing_names.add(falecido)
                        new_records_added += 1
                    # <<< --- END NEW LOGIC --- >>>

                except IndexError:
                    print(f"Skipping block at index {i} due to unexpected row structure.")
                except Exception as e:
                    print(f"Error processing block at index {i}: {e}")

        print(f"\n--- Scraping Summary ---")
        print(f"Successfully added {new_records_added} new records.")
        print(f"Found {duplicate_count} existing records.")
        print(f"Data saved to '{output_csv}'")

    except requests.exceptions.RequestException as e:
        print(f"Error fetching the URL: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    scrape_obituaries_fixed()