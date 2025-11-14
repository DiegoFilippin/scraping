import csv

# --- Configuration ---
# Change this to the path of your CSV file
FILE_NAME = '/Users/felipequadros/DEV-SYNSOFT/No git/cleaned_obituaries.csv'
# ---------------------

try:
    with open(FILE_NAME, mode='r', encoding='utf-8') as file:
        # Create a CSV reader object
        reader = csv.reader(file)

        # Read the header row to get column names
        # next(reader) pulls the current row (the header) from the iterator
        try:
            column_names = next(reader)
            print(f"--- Column Names ({len(column_names)} total) ---")
            for i, col_name in enumerate(column_names):
                print(f"{i + 1}: {col_name.strip()}")

        except StopIteration:
            print(f"Error: The file '{FILE_NAME}' is empty.")
            # We exit here because if the file is empty, there's nothing else to do.
            exit()

        # Iterate over the rest of the rows to count them
        # We start at 0 because the header has already been read
        row_count = 0
        for row in reader:
            row_count += 1

        print("\n--- Row Count ---")
        print(f"Total number of data rows (excluding header): {row_count}")

except FileNotFoundError:
    print(f"Error: The file '{FILE_NAME}' was not found.")
    print("Please make sure the file is in the same directory as the script,")
    print("or update the FILE_NAME variable to the correct path.")
except Exception as e:
    print(f"An unexpected error occurred: {e}")