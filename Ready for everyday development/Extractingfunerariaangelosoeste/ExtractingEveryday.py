import csv
import re
import time
import os
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager

def scrape_with_selenium():
    """
    Scrapes obituary data from funerariaangelosoeste.com.br
    using Selenium with robust waiting, parsing, and resume-on-crash logic.
    """
    
    url = "https://funerariaangelosoeste.com.br/obituarios/"
    csv_filename = "obituaries.csv"
    
    # --- Setup Selenium ---
    print("Setting up Selenium WebDriver...")
    options = webdriver.ChromeOptions()
    
    options.add_argument("--headless") 
    options.add_argument("--window-size=1920,1080")
    options.add_argument("start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument('--disable-logging')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])
    
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # --- CHANGED: Increased timeout from 20 to 60 seconds ---
    wait_long = WebDriverWait(driver, 60)
    wait_short = WebDriverWait(driver, 5)
    
    all_records_seen = set()
    consecutive_duplicates = 0
    page_number = 1
    
    # --- RESUME LOGIC ---
    file_exists = os.path.isfile(csv_filename)
    if file_exists:
        print(f"File '{csv_filename}' found. Loading existing records...")
        try:
            with open(csv_filename, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader) # Skip the header
                for row in reader:
                    if len(row) >= 3:
                        name, dob, dod = row[0], row[1], row[2]
                        all_records_seen.add((name, dob, dod))
            print(f"Loaded {len(all_records_seen)} existing records. Resuming scrape.")
        except Exception as e:
            print(f"Error reading existing CSV: {e}. Starting fresh.")
            file_exists = False
            
    print(f"Starting scrape. Data will be saved to {csv_filename}")

    try:
        driver.get(url)
        
        # --- HANDLE THE NOTIFICATION OVERLAY ---
        try:
            print("Looking for notification overlay...")
            deny_button = wait_long.until(EC.element_to_be_clickable(
                (By.ID, "webpushr-deny-button")
            ))
            driver.execute_script("arguments[0].click();", deny_button)
            print("Clicked 'AINDA NÃO' to close overlay.")
            wait_long.until(EC.invisibility_of_element_located(
                (By.ID, "_prompt_overlay")
            ))
            print("Overlay has disappeared.")
        except TimeoutException:
            print("Notification overlay did not appear, continuing.")
        
        wait_long.until(EC.visibility_of_element_located((By.CLASS_NAME, "jet-filters-pagination")))
        print("Main page content is loaded.")
        
        # --- Open in 'append' mode ('a') ---
        with open(csv_filename, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(['Name', 'Date of Birth', 'Date of Death', 'Age', 'City', 'UF'])

            while True:
                print(f"Scraping page {page_number}...")
                
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                records = soup.find_all('div', class_='jet-listing-grid__item')

                if not records and page_number == 1:
                    print("No records found on the first page. Stopping.")
                    break

                stop_loop = False
                new_records_found_on_page = 0
                
                for record in records:
                    try:
                        name_h2 = record.find('h2', class_='elementor-heading-title')
                        name_tag = name_h2.find('a') if name_h2 else None
                        name = name_tag.text.strip() if name_tag else 'N/A'

                        dob_tag = record.find('svg', class_='e-fas-star')
                        dob_span = dob_tag.find_next('span', class_='elementor-icon-list-text') if dob_tag else None
                        dob = dob_span.text.strip() if dob_span else 'N/A'

                        dod_tag = record.find('svg', class_='e-fas-cross')
                        dod_span = dod_tag.find_next('span', class_='elementor-icon-list-text') if dod_tag else None
                        dod = dod_span.text.strip() if dod_span else 'N/A'
                        
                        age_tag = record.find('svg', class_='e-fas-circle-notch')
                        age_span = age_tag.find_next('span', class_='elementor-icon-list-text') if age_tag else None
                        age_text = age_span.text.strip() if age_span else 'N/A'
                        age_match = re.search(r'\d+', age_text)
                        age = age_match.group(0) if age_match else 'N/A'

                        city_div = record.find('div', class_='elementor-element-9c9b6bc')
                        city_tag = city_div.find('a') if city_div else None
                        city = city_tag.text.strip() if city_tag else 'N/A'
                    except Exception as e:
                        print(f"Error parsing a record: {e}. Skipping.")
                        continue
                        
                    record_tuple = (name, dob, dod)
                    if record_tuple == ('N/A', 'N/A', 'N/A'):
                        continue 

                    # --- MODIFIED DUPLICATE CHECK ---
                    if record_tuple in all_records_seen:
                        consecutive_duplicates += 1
                    else:
                        writer.writerow([name, dob, dod, age, city, 'RS'])
                        all_records_seen.add(record_tuple)
                        consecutive_duplicates = 0
                        new_records_found_on_page += 1

                    if consecutive_duplicates >= 20:
                        print("Stopping: 20 consecutive duplicate records found.")
                        stop_loop = True
                        break
                
                if new_records_found_on_page > 0:
                    print(f"Wrote {new_records_found_on_page} new records from page {page_number}.")
                else:
                    print(f"All records on page {page_number} were already in the CSV.")

                if stop_loop:
                    break 

                # --- Pagination: Find, Click, and Wait ---
                try:
                    try:
                        first_record_on_page = driver.find_element(By.CLASS_NAME, "jet-listing-grid__item")
                    except NoSuchElementException:
                        print("No records found, cannot check for staleness. Stopping.")
                        break

                    next_button = wait_long.until(EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, "div.jet-filters-pagination__item[data-value='next']")
                    ))
                    
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_button)
                    time.sleep(0.5)
                    driver.execute_script("arguments[0].click();", next_button)
                    
                    try:
                        # Wait for old record to disappear (up to 60s)
                        wait_long.until(EC.staleness_of(first_record_on_page))
                        # Wait for new record to appear (up to 60s)
                        wait_long.until(EC.presence_of_element_located((By.CLASS_NAME, "jet-listing-grid__item")))
                    except TimeoutException:
                        print("Page transition wait failed. Stopping to prevent errors.")
                        break
                    
                    page_number += 1

                except (TimeoutException, NoSuchElementException):
                    print("No 'Next' button found. Scraping complete.")
                    break 

    except Exception as e:
        print(f"A major error occurred: {e}")
    
    finally:
        driver.quit()
        print(f"\nScraping finished. Total {len(all_records_seen)} unique records saved to {csv_filename}")

if __name__ == "__main__":
    scrape_with_selenium()