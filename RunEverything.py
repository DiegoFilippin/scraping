import subprocess
from pathlib import Path
import sys

# --- Configuration ---
# The name of your main folder
MASTER_FOLDER_NAME = "Ready for everyday development"

# The name of the script you want to run inside each subfolder
SCRIPT_TO_RUN = "ExtractingEveryday.py"
# ---------------------

# Get the directory where this "run_all_scripts.py" script is located
# We assume the master folder is in the same directory.
base_path = Path.cwd() 
master_folder_path = base_path / MASTER_FOLDER_NAME

# Check if the master folder actually exists
if not master_folder_path.is_dir():
    print(f"Error: Master folder not found at: {master_folder_path}")
    print("Please make sure this script is in the same directory as the 'Ready for everyday development' folder.")
else:
    print(f"Searching in: {master_folder_path}\n")
    
    # Loop through every item in the master folder
    for item in master_folder_path.iterdir():
        
        # Check if the item is a directory
        if item.is_dir():
            subfolder_path = item
            script_path = subfolder_path / SCRIPT_TO_RUN

            # Check if the "ExtractingEveryday.py" script exists in this subfolder
            if script_path.exists():
                print(f"--- Running script in: {subfolder_path.name} ---")
                try:
                    # This is the key part:
                    # We run "python ExtractingEveryday.py"
                    # and set the 'cwd' (current working directory)
                    # to the subfolder.
                    subprocess.run(
                        [sys.executable, SCRIPT_TO_RUN],  # The command
                        cwd=subfolder_path,         # Set the working directory
                        check=True,                 # Raise an error if the script fails
                        capture_output=True,        # Capture stdout/stderr
                        text=True                   # Decode as text
                    )
                    print(f"--- Finished script in: {subfolder_path.name} ---")
                
                except subprocess.CalledProcessError as e:
                    # This catches errors *from* your ExtractingEveryday.py script
                    print(f"!!! ERROR running script in {subfolder_path.name} !!!")
                    print("--- Error Output: ---")
                    print(e.stderr)
                    print("-----------------------")

                except FileNotFoundError:
                    # This catches an error if 'python' isn't found
                    print("!!! ERROR: 'python' command not found. Is Python installed and in your PATH?")
                    break # Stop the loop if python isn't found
                
                print("\n") # Add a space for readability
            
            else:
                # Print a message if the folder doesn't have the script
                print(f"--- Skipping {subfolder_path.name}: '{SCRIPT_TO_RUN}' not found. ---\n")

    print("✅ All subfolders processed.")