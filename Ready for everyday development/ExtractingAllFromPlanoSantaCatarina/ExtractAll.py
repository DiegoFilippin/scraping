# pip install selenium webdriver-manager

from pathlib import Path
from time import sleep
from urllib.parse import urlsplit
import csv

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
    ElementClickInterceptedException,
)
from webdriver_manager.chrome import ChromeDriverManager

URL = "https://planosantacatarina.com.br/novosite/obituarios"

print("Starting full scrape: extracting ALL obituaries...")

def to_relative_link(href: str) -> str:
    if not href:
        return ""
    if href.startswith(("http://", "https://")):
        parts = urlsplit(href)
        path = parts.path.lstrip("/")
        return f"{path}?{parts.query}" if parts.query else path
    return href.lstrip("/")

def wait_for_results_list(driver):
    """Wait for the full results list to appear."""
    print("Waiting for results list (ul.ul)...")
    return WebDriverWait(driver, 40).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "ul.ul"))
    )

def scrape_all_results(driver):
    """Extract ALL <li> entries from results list."""
    print("Scraping ALL results...")
    ul = driver.find_element(By.CSS_SELECTOR, "ul.ul")
    lis = ul.find_elements(By.CSS_SELECTOR, "li")
    print(f"   Found {len(lis)} entries. Extracting...")

    rows = []
    for idx, li in enumerate(lis, 1):
        date_text = name_text = link_text = ""

        try:
            date_text = li.find_element(By.TAG_NAME, "strong").text.strip()
        except Exception:
            pass

        try:
            a = li.find_element(By.TAG_NAME, "a")
            name_text = a.text.strip()
            href = a.get_attribute("href")
            link_text = to_relative_link(href)
        except Exception:
            pass

        if date_text or name_text or link_text:
            row = {"date": date_text, "name": name_text, "link": link_text}
            rows.append(row)
            

    print(f"   Extracted {len(rows)} valid entries.")
    return rows

def save_full_csv(rows):
    filename = "planosantacatarina_TODOS_OBITUARIOS.csv"
    out_path = Path(filename).resolve()

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "name", "link"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"SUCCESS: {len(rows)} registros salvos -> {out_path}")

def main():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    print("Installing ChromeDriver...")
    service = Service(ChromeDriverManager().install())
    print("Launching Chrome...")

    driver = None
    try:
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => false});")
        print("Chrome launched. Loading page...")

        driver.get(URL)
        print(f"Page loaded: {driver.title}")

        print("Waiting for name input field...")
        nome_input = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.NAME, "nome"))
        )
        print("Name input found.")

        print("Waiting for search button...")
        buscar_btn = WebDriverWait(driver, 30).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[name="enviar"][value="Buscar"]'))
        )
        print("Search button found.")

        print('Entering " " (space) in name field...')
        nome_input.clear()
        nome_input.send_keys(" ")
        sleep(0.5)

        print("Clicking 'Buscar'...")
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", buscar_btn)
            buscar_btn.click()
            print("Clicked via .click()")
        except ElementClickInterceptedException:
            print("Click intercepted. Using JavaScript click...")
            driver.execute_script("arguments[0].click();", buscar_btn)

        # Wait for results
        wait_for_results_list(driver)
        sleep(2)  # Let all items render

        # Scrape ALL
        all_rows = scrape_all_results(driver)
        save_full_csv(all_rows)

    except TimeoutException as e:
        print(f"TIMEOUT: {e}")
        if driver:
            driver.save_screenshot("timeout_full_scrape.png")
            print("Screenshot saved: timeout_full_scrape.png")
    except WebDriverException as e:
        print(f"CHROME ERROR: {e}")
    except Exception as e:
        print(f"UNEXPECTED ERROR: {e}")
    finally:
        if driver:
            print("Closing browser...")
            driver.quit()
        print("Done.")

if __name__ == "__main__":
    main()