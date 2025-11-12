import sys
import time
import os
import re
import csv  # Import the CSV module
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, NoSuchElementException

# --- Configuration ---
MAIN_PAGE_URL = "https://falecimentos.funerariasprever.com.br/"
OUTPUT_FILENAME = "falecimentos.csv"  # Output file will be a CSV
# ---------------------

def setup_driver():
    """Sets up the Selenium Chrome WebDriver."""
    print("Initializing Selenium WebDriver...")
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def get_all_names_to_scrape(driver, url):
    """
    Loads the main page and scrapes the list of names and their onclick
    attributes to create a stable list of jobs.
    """
    print(f"Opening main page to get all names: {url}")
    driver.get(url)
    wait = WebDriverWait(driver, 20)
    
    try:
        print("Waiting for the obituaries table to load...")
        table = wait.until(
            EC.presence_of_element_located((By.CLASS_NAME, "listafalecimento"))
        )
        print("Table found. Collecting all names...")
        
        # Find all name links inside the 'Nome' column (td.l)
        name_links = table.find_elements(By.CSS_SELECTOR, "td.l > a")
        
        job_list = []
        for link in name_links:
            try:
                name = link.text
                onclick = link.get_attribute("onclick")
                if name and onclick:
                    # Clean the name right at the source
                    cleaned_name = name.strip().replace("»", "").strip()
                    job_list.append((cleaned_name, onclick))
            except StaleElementReferenceException:
                print("StaleElementReferenceException while gathering names. Retrying...")
                return get_all_names_to_scrape(driver, url)

        print(f"Found {len(job_list)} names to scrape.")
        return job_list

    except TimeoutException:
        print("Error: Timed out waiting for the main table to load.")
        return []

# --- NEW FUNCTION ---
def load_existing_data(filename):
    """
    Loads existing data from the CSV file into a set for fast lookup.
    Returns a set of tuples, where each tuple is a row.
    """
    existing_rows = set()
    if not os.path.exists(filename):
        print("No existing CSV file found. Will create a new one.")
        return existing_rows
        
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader, None) # Skip the header
            
            if header: # Ensure file is not empty
                for row in reader:
                    if row: # Skip empty rows
                        existing_rows.add(tuple(row))
        print(f"Loaded {len(existing_rows)} existing records from {filename}.")
    except Exception as e:
        print(f"Warning: Could not read {filename}. Will start fresh. Error: {e}")
        return set() # Return an empty set if reading fails
        
    return existing_rows
# --- END NEW FUNCTION ---

def scrape_all_details_to_csv(url, output_filename):
    """
    Main function to orchestrate the scraping process.
    Loops through all names, clicks, scrapes data, writes to CSV, and navigates back.
    """
    driver = setup_driver()
    wait = WebDriverWait(driver, 20)
    
    # Get the list of all people to scrape first
    job_list = get_all_names_to_scrape(driver, url)
    
    if not job_list:
        print("No names found to scrape. Exiting.")
        driver.quit()
        return

    print(f"\nStarting to process {len(job_list)} names...")
    print(f"All data will be saved to: {output_filename}")

    # --- MODIFIED BLOCK ---
    # Load existing data first to avoid duplicates
    existing_rows = load_existing_data(output_filename)
    # Check if file exists to determine if we need to write a header
    file_exists = os.path.exists(output_filename)

    # Open the CSV file in 'append' mode ('a') *before* the loop
    try:
        with open(output_filename, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Write the header ONLY if the file is new or was empty
            if not file_exists or len(existing_rows) == 0:
                header = ["Name", "Age", "Gender", "Date of Birth", "Date of Death"]
                writer.writerow(header)
            
            # Loop through our stable job list
            for i, (name, onclick_text) in enumerate(job_list, 1):
                print(f"\n[{i}/{len(job_list)}] Processing: {name}")
                
                try:
                    # Find the link again. This is crucial after navigating back.
                    link_to_click = wait.until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, f"a[onclick=\"{onclick_text}\"]"))
                    )
                    
                    # Click the link
                    link_to_click.click()
                    
                    # --- Parse and Write CSV Logic ---
                    # Wait for the details table to appear
                    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "tabledetails")))
                    
                    details_container = driver.find_element(By.ID, "carregando-detalhes")
                    
                    try:
                        # Find all data cells in order. This is a simple, direct scrape.
                        data_cells = details_container.find_elements(By.CLASS_NAME, "lineborder")
                        
                        # data_cells[0] is the name (we already have it from 'name')
                        # data_cells[1] is Age
                        age = data_cells[1].text.strip()
                        # data_cells[2] is Gender
                        gender = data_cells[2].text.replace("»", "").strip()
                        # data_cells[3] is Date of Birth
                        dob = data_cells[3].text.replace("»", "").strip()
                        # data_cells[4] is Date of Death
                        dod = data_cells[4].text.replace("»", "").strip()

                        # --- NEW LOGIC: Check for duplicates ---
                        row_list = [name, age, gender, dob, dod]
                        row_tuple = tuple(row_list)
                        
                        if row_tuple in existing_rows:
                            print(f"  Record for {name} already exists. Skipping.")
                        else:
                            # Write the collected data to the CSV
                            writer.writerow(row_list)
                            # Add to our in-memory set to avoid duplicates from this run
                            existing_rows.add(row_tuple)
                            print(f"  Successfully scraped and saved new record to CSV: {name}")
                        # --- END NEW LOGIC ---

                    except IndexError:
                        print(f"  Could not parse details for {name}. Missing data. Skipping.")
                    except Exception as e:
                        print(f"  Error parsing details for {name}: {e}. Skipping.")
                    # -----------------------------------
                    
                    # Click the "back" button to return to the main list
                    print("  Clicking 'back' button...")
                    back_button_element = wait.until(
                        EC.presence_of_element_located((By.XPATH, "//a[contains(@onclick, 'backToForm')]"))
                    )
                    driver.execute_script("arguments[0].click();", back_button_element)
        
                    # Wait for the main table to be visible again before the next loop
                    print("  Waiting for main list to reappear...")
                    wait.until(
                        EC.visibility_of_element_located((By.CLASS_NAME, "listafalecimento"))
                    )
                    
                except TimeoutException:
                    print(f"  Timed out while processing {name}. Reloading page and skipping.")
                    driver.get(url)
                    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "listafalecimento")))
                except (NoSuchElementException, StaleElementReferenceException) as e:
                    print(f"  Could not find element for {name}: {e}. Reloading page and skipping.")
                    driver.get(url)
                    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "listafalecimento")))
                except Exception as e:
                    print(f"  An unexpected error occurred for {name}: {e}. Reloading and skipping.")
                    driver.get(url)
                    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "listafalcontent")))

    except IOError as e:
        print(f"Error: Could not write to file {output_filename}. {e}")
    except Exception as e:
        print(f"A critical error occurred: {e}")
    
    finally:
        if driver:
            print("\n-------------------------------------------------")
            print(f"Scraping complete! Data saved to: {output_filename}")
            print("-------------------------------------------------")
            driver.quit()

if __name__ == "__main__":
    scrape_all_details_to_csv(MAIN_PAGE_URL, OUTPUT_FILENAME)