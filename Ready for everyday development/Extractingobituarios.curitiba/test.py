import requests

URL = "https://obituarios.curitiba.pr.gov.br/publico/falecimentos.aspx"
OUTPUT_FILE = "debug_page.html"
HEADERS = {'User-Agent': 'Mozilla/5.0'}

print(f"Fetching HTML from {URL}...")

try:
    # 1. Fetch the page
    response = requests.get(URL, headers=HEADERS)
    response.raise_for_status()  # Check for HTTP errors

    # 2. Save the content to a file
    # We use 'wb' (write binary) and response.content
    # to avoid any text encoding issues.
    with open(OUTPUT_FILE, 'wb') as f:
        f.write(response.content)

    print(f"\nSuccessfully saved HTML to: {OUTPUT_FILE}")
    print("You can now open this file in your browser or a text editor.")

except requests.RequestException as e:
    print(f"An error occurred: {e}")