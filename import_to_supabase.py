import pandas as pd
from sqlalchemy import create_engine
from tqdm import tqdm
import time
import sys
import re

# --- CONFIGURATION ---
SUPABASE_DB_URL = "postgresql://postgres:zshUTv2PtZ9UYWyP@db.txeijevdnhmqeffgyjcg.supabase.co:5432/postgres"

CSV_FILE = "cleaned_obituaries.csv"
# --- END CONFIGURATION ---

CONTACT_COLUMNS = [
    'contact_spouse', 'contact_parents', 'contact_children', 'contact_inlaws',
    'contact_grandchildren', 'contact_great_grandchildren', 'contact_siblings',
    'contact_other_family', 'contact_generic_family'
]

CASOS_COLUMN_MAP = {
    'deceased_name': 'nome_completo_falecido',
    'date_of_death': 'data_obito',
    'time_of_death': 'hora_obito',
    'date_of_birth': 'data_nascimento',
    'age': 'idade',
    'gender': 'genero',
    'profession': 'profissao',
    'place_of_death': 'local_obito',
    'city': 'cidade',
    'state_uf': 'estado_uf',
    'burial_details': 'detalhes_sepultamento',
    'other_info': 'outras_info',
    'source_link': 'link_fonte'
}

def get_db_engine():
    try:
        engine = create_engine(SUPABASE_DB_URL)
        with engine.connect() as conn:
            pass
        return engine
    except Exception as e:
        print(f"FATAL ERROR: Could not connect to Supabase. {e}")
        sys.exit()

def clean_name(name):
    if not isinstance(name, str):
        return None
    name = re.sub(r'\s+', ' ', name).strip()
    return name if len(name) > 2 else None

def main():
    start_time = time.time()
    print(f"Connecting to Supabase...")
    engine = get_db_engine()
    
    print(f"Loading '{CSV_FILE}'...")
    df = pd.read_csv(CSV_FILE, low_memory=False)
    print(f"Loaded {len(df)} rows.")

    # --- Global Date Cleaning ---
    print("Cleaning dates globally...")
    df['date_of_death'] = pd.to_datetime(df['date_of_death'], dayfirst=True, errors='coerce')
    df['date_of_birth'] = pd.to_datetime(df['date_of_birth'], dayfirst=True, errors='coerce')
    df['date_of_death_str'] = df['date_of_death'].dt.strftime('%Y-%m-%d').fillna('1900-01-01')
    print("Date cleaning complete.")
    print("---")

    # === PHASE 1: Extract unique contacts ===
    print("PHASE 1: Extracting contacts...")
    unique_contacts = set()
    for col in CONTACT_COLUMNS:
        if col in df.columns:
            names = df[col].dropna().astype(str).str.split(r'[,;]')
            for name in names.explode():
                cleaned = clean_name(name)
                if cleaned:
                    unique_contacts.add(cleaned)
    contacts_df = pd.DataFrame(list(unique_contacts), columns=['nome_completo'])
    print(f"Found {len(contacts_df)} unique contacts.")

    # === PHASE 2: Bulk-insert contacts ===
    print("PHASE 2: Inserting contacts...")
    try:
        # Use safe chunksize
        contacts_df.to_sql('contatos', engine, if_exists='append', index=False, method=None, chunksize=5000)
        print(f"Contacts inserted.")
    except Exception as e:
        print(f"Error inserting contacts: {e}")
        print("Stopping script. Please TRUNCATE tables and try again.")
        sys.exit()

    # === PHASE 3: Fetch contact map ===
    print("PHASE 3: Fetching contact map...")
    contact_map = pd.read_sql("SELECT id, nome_completo FROM contatos", engine)
    contact_lookup = pd.Series(contact_map.id.values, index=contact_map.nome_completo).to_dict()
    print(f"Contact map created with {len(contact_lookup)} entries.")

    # === PHASE 4: Insert 'casos' ===
    print("PHASE 4: Preparing 'casos'...")
    casos_df = df[CASOS_COLUMN_MAP.keys()].copy()
    casos_df.rename(columns=CASOS_COLUMN_MAP, inplace=True)
    
    print("  > Cleaning 'hora_obito' with explicit format...")
    casos_df['hora_obito'] = pd.to_datetime(
        casos_df['hora_obito'], 
        format='%H:%M',
        errors='coerce'
    ).dt.time
    
    print("  > Cleaning 'estado_uf'...")
    casos_df['estado_uf'] = casos_df['estado_uf'].astype(str).str.slice(0, 2).replace(['NaT', 'nan', 'No'], [None, None, None])

    print("Inserting 'casos'...")
    try:
        # Use safe chunksize
        casos_df.to_sql('casos', engine, if_exists='append', index=False, method=None, chunksize=5000)
        print(f"Successfully inserted {len(casos_df)} casos.")
    except Exception as e:
        print(f"FATAL ERROR inserting casos: {e}")
        sys.exit()

    # === PHASE 5: Fetch 'casos' map ===
    print("PHASE 5: Fetching caso map...")
    casos_map = pd.read_sql("SELECT id, nome_completo_falecido, data_obito FROM casos", engine)
    casos_map['data_obito'] = pd.to_datetime(casos_map['data_obito']).dt.strftime('%Y-%m-%d').fillna('1900-01-01')
    casos_lookup = pd.Series(
        casos_map.id.values, 
        index=zip(casos_map.nome_completo_falecido, casos_map.data_obito)
    ).to_dict()
    print(f"Map created with {len(casos_lookup)} entries.")

    # === PHASE 6: Relationships ===
    print(f"PHASE 6: Building relationships list in memory...")
    relationships_to_insert = []
    
    for _, row in tqdm(df.iterrows(), total=len(df)):
        caso_key = (row['deceased_name'], row['date_of_death_str'])
        caso_id = casos_lookup.get(caso_key)
        
        if not caso_id:
            continue 

        for col in CONTACT_COLUMNS:
            if col in row and pd.notna(row[col]):
                rel_type = col.replace('contact_', '').capitalize()
                names = re.split(r'[,;]', str(row[col]))
                for name in names:
                    cleaned_name = clean_name(name)
                    if cleaned_name:
                        contact_id = contact_lookup.get(cleaned_name)
                        if contact_id:
                            # The typo fix
                            relationships_to_insert.append({
                                'caso_id': caso_id,
                                'contato_id': contact_id, 
                                'tipo_parentesco': rel_type
                            })

    print(f"\nFinished building. Found {len(relationships_to_insert)} total relationship records.")
    
    if not relationships_to_insert:
        print("No relationships found. Exiting.")
        sys.exit()

    print("Converting to DataFrame and dropping duplicates...")
    rel_df = pd.DataFrame(relationships_to_insert)
    initial_count = len(rel_df)
    rel_df.drop_duplicates(inplace=True)
    final_count = len(rel_df)
    print(f"Removed {initial_count - final_count} duplicate relationships.")

    print(f"Inserting {final_count} unique relationships in chunks...")
    try:
        # Use safe chunksize
        rel_df.to_sql(
            'relacionamentos',
            engine,
            if_exists='append',
            index=False,
            method=None,
            chunksize=500 
        )
    except Exception as e:
        print(f"--- FATAL ERROR during final insert ---")
        print(f"Error: {e}")
        sys.exit()

    print("---")
    end_time = time.time()
    print(f"🎉 DONE! Process complete in {end_time - start_time:.2f} seconds.")

if __name__ == "__main__":
    main()