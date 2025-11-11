import requests
import csv
import time
from bs4 import BeautifulSoup

# --- Configuration ---

# A generic base URL for demonstration purposes.
# Replace this with the site you have permission to check.
BASE_URL = "https://m.grupoangelus.com.br/funeraria/" 

# The text or HTML snippet that indicates a "Not Found" page.
# This is often a "soft 404" where the server returns a 200 OK status
# but the page content says "Not Found".
NOT_FOUND_TEXT_1 = "404"
NOT_FOUND_TEXT_2 = "Página não encontrada" # From your example
NOT_FOUND_TEXT_3 = "Page not found"

# A user-agent to identify your script (good practice)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# The CSV file where we'll save the results
OUTPUT_CSV = "available_pages.csv"

# --- Main Script ---

def check_page_availability(page_number):
    """
    Checks if a specific page number is available.
    Returns the URL if available, otherwise returns None.
    """
    url = f"{BASE_URL}{page_number}"
    
    try:
        # Make the HTTP GET request
        response = requests.get(url, headers=HEADERS, timeout=10)
        
        # --- Check 1: HTTP Status Code ---
        # The best first check. If it's a 404, it's definitely not found.
        if response.status_code == 404:
            print(f"Page {page_number}: Not found (HTTP 404)")
            return None
            
        # --- Check 2: Page Content (for "Soft 404s") ---
        # This handles cases where the page returns a 200 OK status,
        # but the content is actually a "Not Found" message.
        
        # We can use BeautifulSoup to parse the HTML, as in your example
        soup = BeautifulSoup(response.text, 'html.parser')

        # Check for the specific <div> with class "container"
        container_div = soup.find('div', class_='container')
        if container_div:
            h1 = container_div.find('h1')
            h2 = container_div.find('h2')
            
            # Check if the h1 and h2 tags exist and contain the 404 text
            if (h1 and h1.get_text(strip=True) == NOT_FOUND_TEXT_1) or \
               (h2 and h2.get_text(strip=True) == NOT_FOUND_TEXT_2):
                print(f"Page {page_number}: Not found (Soft 404 content detected)")
                return None

        # A simpler check (if the HTML check fails) is to just look for the text
        page_content_lower = response.text.lower()
        if NOT_FOUND_TEXT_2.lower() in page_content_lower or \
           NOT_FOUND_TEXT_3.lower() in page_content_lower:
            print(f"Page {page_number}: Not found (Soft 404 text detected)")
            return None

        # If it's not a 404 and doesn't contain the "not found" text,
        # we'll assume it's an available page.
        print(f"Page {page_number}: Found! Saving URL.")
        return url
        
    except requests.RequestException as e:
        # Handle network errors, timeouts, etc.
        print(f"Page {page_number}: Error checking URL {url} - {e}")
        return None

def main():
    """
    Main function to loop through pages and write to CSV.
    """
    available_urls = []
    
    # Loop from 1 to 1000
    for i in range(1, 1001):
        available_url = check_page_availability(i)
        
        if available_url:
            available_urls.append([available_url]) # Add as a list for the CSV writer
            
        # --- Polite Practice ---
        # Wait for 1 second between requests to avoid
        # overwhelming the server.
        time.sleep(0.1) 

    # --- Save results to CSV ---
    if not available_urls:
        print("\nNo available pages were found.")
        return

    print(f"\nFinished checking. Found {len(available_urls)} available pages.")
    print(f"Saving results to {OUTPUT_CSV}...")
    
    try:
        with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Available_URL']) # Write the header
            writer.writerows(available_urls) # Write all the data
        print("Successfully saved to CSV.")
        
    except IOError as e:
        print(f"Error writing to CSV file: {e}")

# Run the main script
if __name__ == "__main__":
    main()