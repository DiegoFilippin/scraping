import requests
import csv
import time
from bs4 import BeautifulSoup

# --- Configuration ---

INPUT_CSV = "available_pages.csv" # The file to read from and write to
COLUMN_NAME = "Available_URL"     # The column header in the CSV

# A user-agent to identify your script (good practice)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# The class list of the div you want to filter out
UNWANTED_DIV_CLASSES = "fixed inset-0 flex items-center justify-center bg-gray-900/90 z-50"

# --- Main Script ---

def read_urls_from_csv(filename):
    """
    Reads the list of URLs from the specified CSV file.
    """
    urls = []
    try:
        with open(filename, 'r', newline='', encoding='utf-8') as f:
            # Use DictReader to easily read by column name
            reader = csv.DictReader(f)
            for row in reader:
                if COLUMN_NAME in row:
                    urls.append(row[COLUMN_NAME])
        if not urls:
            print(f"No URLs found in {filename} under column '{COLUMN_NAME}'.")
        return urls
    except FileNotFoundError:
        print(f"Error: The file {filename} was not found.")
        return []
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        return []

def check_url_for_div(url):
    """
    Checks a single URL. Returns True if the page is valid (div not found),
    and False if the unwanted div is found or an error occurs.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        
        # Check for HTTP errors
        if response.status_code != 200:
            print(f"Skipping {url}: Received status code {response.status_code}")
            return True # We'll keep it, as it might be a temporary server error
            
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Look for the unwanted div
        unwanted_div = soup.find('div', class_=UNWANTED_DIV_CLASSES)
        
        if unwanted_div:
            print(f"Filtering out {url}: Unwanted div found.")
            return False # This URL will be *removed*
        else:
            print(f"Keeping {url}: Page is clean.")
            return True # This URL will be *kept*

    except requests.RequestException as e:
        print(f"Error checking {url}: {e}. Keeping link by default.")
        return True # Keep the link if we can't check it (e.g., timeout)

def write_urls_to_csv(filename, urls):
    """
    Writes the given list of URLs back to the CSV file,
    overwriting its previous contents.
    """
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([COLUMN_NAME]) # Write the header
            for url in urls:
                writer.writerow([url])
        print(f"\nSuccessfully saved {len(urls)} filtered URLs to {filename}.")
    except IOError as e:
        print(f"Error writing to CSV file: {e}")

def main():
    """
    Main function to read, filter, and re-write the URLs.
    """
    print(f"Starting filter process for {INPUT_CSV}...")
    
    # 1. Read URLs
    urls_to_check = read_urls_from_csv(INPUT_CSV)
    if not urls_to_check:
        print("No URLs to process. Exiting.")
        return

    print(f"Found {len(urls_to_check)} URLs. Checking each one...")
    
    filtered_urls = []
    
    # 2. Check each URL
    for url in urls_to_check:
        if check_url_for_div(url):
            filtered_urls.append(url)
        
        # --- Polite Practice ---
        # Wait for 1 second between requests
        time.sleep(1)

    # 3. Write filtered list back to CSV
    write_urls_to_csv(INPUT_CSV, filtered_urls)

# Run the main script
if __name__ == "__main__":
    main()