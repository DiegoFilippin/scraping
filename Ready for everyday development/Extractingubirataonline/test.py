import pandas as pd
import os

# --- Configuração ---
# O nome do arquivo que você enviou
input_file = 'obituarios_ubirata.csv'
# O nome do novo arquivo que será criado
output_file = 'obituarios_filtrado.csv'
# A coluna que queremos verificar
column_to_check = 'Nome'
# O texto que identifica as linhas a serem removidas
string_to_remove = 'obituário'
# ---

try:
    # 1. Verifica se o arquivo de entrada existe
    if not os.path.exists(input_file):
        print(f"Erro: O arquivo '{input_file}' não foi encontrado.")
        print("Por favor, certifique-se de que o nome do arquivo está correto e no mesmo diretório do script.")
    else:
        print(f"Lendo o arquivo '{input_file}'...")
        
        # 2. Lê o arquivo CSV. Usamos encoding='utf-8' para garantir que acentos
        # como 'á' e 'ç' sejam lidos corretamente.
        df = pd.read_csv(input_file, encoding='utf-8')
        
        original_row_count = len(df)
        print(f"Arquivo lido. Total de linhas: {original_row_count}")
        
        # 3. Verifica se a coluna 'Nome' existe
        if column_to_check not in df.columns:
            print(f"Erro: A coluna '{column_to_check}' não foi encontrada no arquivo.")
            print(f"Colunas disponíveis: {list(df.columns)}")
        else:
            print(f"Filtrando linhas que contêm '{string_to_remove}' na coluna '{column_to_check}' (ignorando maiúsculas/minúsculas)...")

            # 4. Cria a condição de filtro
            #  .str.contains(...): Procura pela string
            #  case=False: Faz a busca ignorar maiúsculas/minúsculas (Ex: 'Obituário' e 'obituário' serão encontrados)
            #  na=False: Trata células vazias (NaN) como "não contém", para não as remover por engano.
            condition_to_drop = df[column_to_check].str.contains(string_to_remove, case=False, na=False)

            # 5. Inverte a condição (~) para MANTER apenas as linhas que NÃO contêm a string
            df_cleaned = df[~condition_to_drop]
            
            cleaned_row_count = len(df_cleaned)
            rows_removed = original_row_count - cleaned_row_count
            
            print(f"Filtro concluído.")
            print(f"Linhas removidas: {rows_removed}")
            print(f"Novo total de linhas: {cleaned_row_count}")

            # 6. Salva o DataFrame limpo em um novo arquivo CSV
            #  index=False: Evita que o pandas salve uma nova coluna de índice no CSV
            #  encoding='utf-8': Garante que os acentos sejam salvos corretamente no novo arquivo
            df_cleaned.to_csv(output_file, index=False, encoding='utf-8')
            
            print(f"\nArquivo limpo foi salvo com sucesso em '{output_file}'.")

except pd.errors.EmptyDataError:
    print(f"Erro: O arquivo '{input_file}' está vazio.")
except Exception as e:
    print(f"Ocorreu um erro inesperado: {e}")
