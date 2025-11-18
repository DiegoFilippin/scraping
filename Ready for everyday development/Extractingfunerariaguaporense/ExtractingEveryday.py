import requests
import pandas as pd
import json

# 1. Setup
url = "https://funerariaguaporense.com.br/php/__ajax.php"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest"
}

payload = {
    '__action': 'getObituario'
}

try:
    # 2. Request Data
    print(f"Fetching data...")
    response = requests.post(url, headers=headers, data=payload)
    response.raise_for_status()
    
    data = response.json()
    
    # 3. Create DataFrame
    df = pd.DataFrame(data)

    # 4. Clean 'idade' (Keep only numbers)
    # This looks for the first group of digits (\d+) and throws away the rest (" anos")
    if 'idade' in df.columns:
        df['idade'] = df['idade'].astype(str).str.extract(r'(\d+)')

    # 5. Organize Columns
    target_columns = [
        'nome', 'idade', 'cidade', 'data_cerimonia', 
        'data_falecimento', 'data_sepultamento', 'estado'
    ]
    
    # Filter to only existing columns to prevent errors
    df_final = df[df.columns.intersection(target_columns)].copy()

    # Rename
    if 'estado' in df_final.columns:
        df_final.rename(columns={'estado': 'UF'}, inplace=True)
    
    # Add UF column if it doesn't exist
    if 'UF' not in df_final.columns:
        df_final['UF'] = 'RS'

    # Reorder
    desired_order = [
        'cidade', 'data_cerimonia', 'data_falecimento', 
        'data_sepultamento', 'UF', 'idade', 'nome'
    ]
    # Only select columns that actually exist
    cols_to_order = [c for c in desired_order if c in df_final.columns]
    df_final = df_final[cols_to_order]

    # 6. Save
    output_filename = "obituaries.csv"
    df_final.to_csv(output_filename, index=False, encoding='utf-8-sig')
    
    print(f"Success! Saved {len(df_final)} rows to {output_filename}")
    print(df_final[['nome', 'idade']].head())

except Exception as e:
    print(f"Error: {e}")