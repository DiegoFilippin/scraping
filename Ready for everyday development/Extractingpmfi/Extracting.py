import requests
import pandas as pd
from bs4 import BeautifulSoup

def get_text(element):
    """Helper function to safely get stripped text from a BeautifulSoup element."""
    if element:
        return element.get_text(strip=True)
    return None

def scrape_obituarios():
    """
    Scrapes obituary data from the PMFI website and saves it to a CSV file.
    """
    url = "https://www3.pmfi.pr.gov.br/PSIPortal/SircofWeb/Formularios/wfrmSircObituario_Site.aspx"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    print(f"🚀 Fetching data from {url}...")
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()  # Raise an exception for bad status codes
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching the page: {e}")
        return

    soup = BeautifulSoup(response.content, 'html.parser')
    
    # Find the main table that contains all the obituary entries
    main_table = soup.find('table', id='wucSircObituario_DataList1_dtlFalecimentos')
    
    if not main_table:
        print("❌ Could not find the main data table (id='wucSircObituario_DataList1_dtlFalecimentos').")
        return

    data_list = []
    
    # Find all 'tr' (rows) directly within the main table's tbody
    # Each 'tr' corresponds to one person's record
    rows = main_table.find_all('tr', recursive=False)
    
    print(f"Found {len(rows)} entries. Processing...")

    for row in rows:
        data = {}
        
        # --- Extract data using partial ID matches ---
        
        # Name
        name_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblNome_'))
        data['name'] = get_text(name_tag)
        
        # Age
        age_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblIdade_'))
        age_raw = get_text(age_tag)
        data['age'] = age_raw.split(' ')[0] if age_raw else None # Get "48" from "48 Anos"
        
        # Filiação (Parents)
        filiacao_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblFiliacao0_'))
        filiacao_raw = get_text(filiacao_tag)
        data['Filiação'] = filiacao_raw.replace('&amp;', 'e') if filiacao_raw else None # Replace &amp; with e
        
        # Profissão (Profession)
        profissao_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_lblProfissao0_'))
        data['Profissão'] = get_text(profissao_tag)
        
        # Causa Mortis (Cause of Death)
        causa_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_Label13_'))
        data['Causa Mortis'] = get_text(causa_tag)
        
        # Falecimento (Date/Time of Death)
        falecimento_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_Label14_'))
        data['Falecimento'] = get_text(falecimento_tag) # .strip() is handled by get_text
        
        # Local do Falecimento (Place of Death)
        local_tag = row.find('span', id=lambda x: x and x.startswith('wucSircObituario_DataList1_dtlFalecimentos_Label15_'))
        data['Local do Falecimento'] = get_text(local_tag)
        
        # Only add to list if a name was found (to skip potential empty rows)
        if data['name']:
            data_list.append(data)

    if not data_list:
        print("⚠️ No data was extracted. The website structure might have changed.")
        return

    # --- Create DataFrame and save to CSV ---
    
    # Define column order as requested
    columns = [
        'name', 
        'age', 
        'Filiação', 
        'Profissão', 
        'Causa Mortis', 
        'Falecimento', 
        'Local do Falecimento'
    ]
    
    df = pd.DataFrame(data_list, columns=columns)
    
    output_filename = 'obituarios_pmfi.csv'
    df.to_csv(output_filename, index=False, encoding='utf-8-sig')
    
    print(f"\n✅ Success! Data saved to {output_filename}")
    print(df.head())

# --- Run the scraper ---
if __name__ == "__main__":
    scrape_obituarios()