import csv
import re
import time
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
    using Selenium to handle AJAX pagination.
    """
    
    url = "https://funerariaangelosoeste.com.br/obituarios/"
    csv_filename = "obituarios_selenium.csv"
    
    # --- Setup Selenium ---
    print("Setting up Selenium WebDriver...")
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless")  # Uncomment this line to run without a visible browser window
    options.add_argument("--window-size=1920,1080")
    options.add_argument("start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    
    # Use webdriver-manager to automatically handle the driver
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # Define our explicit wait timeouts
    wait_long = WebDriverWait(driver, 20) # For page elements to load
    wait_short = WebDriverWait(driver, 5)  # For the loader to appear
    
    # --- End Setup ---

    all_records_seen = set()
    consecutive_duplicates = 0
    page_number = 1
    
    print(f"Starting scrape. Data will be saved to {csv_filename}")

    try:
        driver.get(url)
        
        # Wait for the first page's content (the pagination bar) to be visible
        wait_long.until(EC.visibility_of_element_located((By.CLASS_NAME, "jet-filters-pagination")))
        print("Initial page loaded.")
        
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Name', 'Date of Birth', 'Date of Death', 'Age', 'City'])

            while True:
                print(f"Scraping page {page_number}...")
                
                # Let the page settle after a click
                time.sleep(1) 
                
                # Get page HTML and parse with BeautifulSoup
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                records = soup.find_all('div', class_='jet-listing-grid__item')

                if not records and page_number == 1:
                    print("No records found on the first page. Stopping.")
                    break

                stop_loop = False
                for record in records:
                    # --- Data Extraction ---
                    try:
                        name_tag = record.find('h2', class_='elementor-heading-title').find('a')
                        name = name_tag.text.strip() if name_tag else 'N/A'

                        dob_tag = record.find('svg', class_='e-fas-star')
                        dod_tag = record.find('svg', class_='e-fas-cross')
                        age_tag = record.find('svg', class_='e-fas-circle-notch')

                        dob = dob_tag.find_next('span', class_='elementor-icon-list-text').text.strip() if dob_tag else 'N/A'
                        dod = dod_tag.find_next('span', class_='elementor-icon-list-text').text.strip() if dod_tag else 'N/A'
                        
                        age_text = age_tag.find_next('span', class_='elementor-icon-list-text').text.strip() if age_tag else 'N/A'
                        age_match = re.search(r'\d+', age_text)
                        age = age_match.group(0) if age_match else 'N/A'

                        city_tag = record.find('div', class_='elementor-element-9c9b6bc').find('a')
                        city = city_tag.text.strip() if city_tag else 'N/A'
                    
                    except Exception as e:
                        print(f"Error parsing a record: {e}. Skipping.")
                        continue # Skip this broken record
                        
                    # --- Duplicate Check ---
                    record_tuple = (name, dob, dod)
                    if record_tuple in all_records_seen:
                        consecutive_duplicates += 1
                    else:
                        all_records_seen.add(record_tuple)
                        consecutive_duplicates = 0 # Reset counter on new record

                    if consecutive_duplicates >= 20:
                        print("Stopping: 20 consecutive duplicate records found.")
                        stop_loop = True
                        break
                    
                    writer.writerow([name, dob, dod, age, city])

                if stop_loop:
                    break # Break the outer 'while' loop

                # --- Pagination: Find and Click 'Next' ---
                try:
                    # Find the 'Próximo' button
                    next_button = wait_long.until(EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, "div.jet-filters-pagination__item[data-value='next']")
                    ))
                    
                    # Scroll to the button to make sure it's clickable
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_button)
                    time.sleep(0.5) # Give scroll a moment
                    
                    next_button.click()
                    
                    # --- Wait for content to refresh ---
                    # This is the most important part. We wait for the loader
                    # to appear, and then wait for it to disappear.
                    loader_locator = (By.CLASS_NAME, "jet-listing-grid__loader")
                    try:
                        wait_short.until(EC.visibility_of_element_located(loader_locator))
                        wait_long.until(EC.invisibility_of_element_located(loader_locator))
                    except TimeoutException:
                        # Sometimes the loader is too fast to catch.
                        print("Loader was not detected, using a short sleep as fallback.")
                        time.sleep(2) # Fallback sleep
                    
                    page_number += 1

                except (TimeoutException, NoSuchElementException):
                    # This means the 'Next' button is gone. We are done.
                    print("No 'Next' button found. Scraping complete.")
                    break # Exit the while loop

    except Exception as e:
        print(f"A major error occurred: {e}")
    
    finally:
        # Always close the browser
        driver.quit()
        print(f"\nScraping finished. {len(all_records_seen)} unique records saved to {csv_filename}")

# Run the scraper
if __name__ == "__main__":
    scrape_with_selenium()