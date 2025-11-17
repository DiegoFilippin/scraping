import subprocess
from pathlib import Path
import sys

# --- Configuration ---
# The name of your main folder
MASTER_FOLDER_NAME = "Ready for everyday development"

# The scripts you want to run, in order
SCRIPT_ONE = "ExtractingEveryday.py"
SCRIPT_TWO = "AddingState.py"
# ---------------------

def run_script_in_subfolder(subfolder_path, script_name):
    """
    Helper function to find and run a specific Python script
    in a given subfolder.
    """
    script_path = subfolder_path / script_name

    # Check if the script exists in this subfolder
    if script_path.exists():
        print(f"--- Running '{script_name}' in: {subfolder_path.name} ---")
        try:
            # This is the key part:
            # We run "python [script_name]"
            # and set the 'cwd' (current working directory)
            # to the subfolder.
            subprocess.run(
                [sys.executable, script_name],  # The command
                cwd=subfolder_path,         # Set the working directory
                check=True,                 # Raise an error if the script fails
                capture_output=True,        # Capture stdout/stderr
                text=True                   # Decode as text
            )
            print(f"--- Finished script in: {subfolder_path.name} ---")
        
        except subprocess.CalledProcessError as e:
            # This catches errors *from* your script
            print(f"!!! ERROR running '{script_name}' in {subfolder_path.name} !!!")
            print("--- Error Output: ---")
            print(e.stderr)
            print("-----------------------")

        except FileNotFoundError:
            # This catches an error if 'python' isn't found
            print("!!! ERROR: 'python' command not found. Is Python installed and in your PATH?")
            return False # Return False to stop the main loop
        
        print("\n") # Add a space for readability
    
    else:
        # Print a message if the folder doesn't have the script
        print(f"--- Skipping {subfolder_path.name}: '{script_name}' not found. ---\n")
    
    return True # Return True to continue

# --- Main Execution ---

# Get the directory where this script is located
base_path = Path.cwd() 
master_folder_path = base_path / MASTER_FOLDER_NAME

# Check if the master folder actually exists
if not master_folder_path.is_dir():
    print(f"Error: Master folder not found at: {master_folder_path}")
    print(f"Please make sure this script is in the same directory as the '{MASTER_FOLDER_NAME}' folder.")
else:
    print(f"Searching in: {master_folder_path}\n")
    
    # --- PASS 1: Run SCRIPT_ONE ---
    print(f"--- Starting Pass 1: {SCRIPT_ONE} ---")
    for item in master_folder_path.iterdir():
        if item.is_dir():
            if not run_script_in_subfolder(item, SCRIPT_ONE):
                break # Stop if python isn't found
    print(f"✅ Finished Pass 1.\n")

    # --- PASS 2: Run SCRIPT_TWO ---
    print(f"--- Starting Pass 2: {SCRIPT_TWO} ---")
    for item in master_folder_path.iterdir():
        if item.is_dir():
            if not run_script_in_subfolder(item, SCRIPT_TWO):
                break # Stop if python isn't found
    print(f"✅ Finished Pass 2.\n")

    print("🎉 All passes completed.")