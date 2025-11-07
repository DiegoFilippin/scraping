import csv
import logging
import os

# --- Configuration ---
INPUT_FILENAME = 'planosantacatarina_TODOS_OBITUARIOS.csv'
OUTPUT_FILENAME = 'planosantacatarina_TODOS_OBITUARIOS_corrigido.csv'
URL_PREFIX = 'https://planosantacatarina.com.br/'
LINK_COLUMN_NAME = 'link'
# ---------------------

# Set up basic logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')

def process_csv():
    logging.info(f"Starting to process {INPUT_FILENAME}...")

    # Check if the input file exists
    if not os.path.exists(INPUT_FILENAME):
        logging.error(f"Error: Input file not found at {INPUT_FILENAME}")
        print(f"Error: Could not find the file '{INPUT_FILENAME}'. Please make sure it's in the same directory as the script.")
        return

    try:
        with open(INPUT_FILENAME, mode='r', encoding='utf-8') as infile:
            # Use csv.DictReader to easily access columns by name
            reader = csv.DictReader(infile)
            
            fieldnames = reader.fieldnames
            
            # Check if the required 'link' column exists
            if LINK_COLUMN_NAME not in fieldnames:
                logging.error(f"Error: Column '{LINK_COLUMN_NAME}' not found in the CSV.")
                print(f"Error: The CSV file must have a column named '{LINK_COLUMN_NAME}'.")
                return

            # Open the output file to write the modified data
            with open(OUTPUT_FILENAME, mode='w', encoding='utf-8', newline='') as outfile:
                # Use csv.DictWriter
                writer = csv.DictWriter(outfile, fieldnames=fieldnames)
                
                # Write the header row
                writer.writeheader()
                
                logging.info(f"Writing corrected data to {OUTPUT_FILENAME}...")
                
                processed_count = 0
                # Process each row in the CSV
                for row in reader:
                    # Get the original link
                    original_link = row[LINK_COLUMN_NAME]
                    
                    # Check if the link is not empty and doesn't already have the prefix
                    if original_link and not original_link.startswith(URL_PREFIX):
                        # Prepend the prefix
                        corrected_link = URL_PREFIX + original_link
                        # Update the row dictionary
                        row[LINK_COLUMN_NAME] = corrected_link
                        logging.debug(f"Corrected link: {corrected_link}")
                    elif not original_link:
                        logging.warning(f"Row {reader.line_num} has an empty link.")
                    else:
                        logging.info(f"Row {reader.line_num} link already seems correct. Skipping prefix.")
                    
                    # Write the (potentially modified) row to the new file
                    writer.writerow(row)
                    processed_count += 1

                logging.info(f"Successfully processed {processed_count} rows.")
                print(f"\nDone! Processed {processed_count} rows.")
                print(f"The corrected file has been saved as: {OUTPUT_FILENAME}")

    except FileNotFoundError:
        # This is a fallback, though os.path.exists should catch it.
        logging.error(f"Error: {INPUT_FILENAME} not found.")
        print(f"Error: Could not find '{INPUT_FILENAME}'.")
    except Exception as e:
        logging.error(f"An unexpected error occurred: {e}")
        print(f"An error occurred: {e}")

# Run the function
if __name__ == "__main__":
    process_csv()


