import os
from pathlib import Path

def create_messy_project():
    root = Path("test_project_root")
    root.mkdir(exist_ok=True)

    # 1. Create a hidden folder (Should be ignored)
    hidden_dir = root / ".config"
    hidden_dir.mkdir(exist_ok=True)
    
    # 2. Create a standard subfolder
    sub_dir = root / "src"
    sub_dir.mkdir(exist_ok=True)

    # --- FILE 1: The "Everything" File (in root) ---
    file1_content = """#!/usr/bin/env python3
# This shebang must be preserved!

import os

# Standard single line comment
def hello_world():
    \"\"\"
    This is a docstring.
    It should only be removed if -x is used.
    \"\"\"
    
    
    print("Hello") # Inline comment
    
    # Another comment after some white lines
    
    return True

# Final comment at end of file
"""

    # --- FILE 2: The Indentation Trap (in src) ---
    file2_content = """
def nested_logic():
    if True:
        # Heavily indented comment
        if 1 == 1:
            # Another one
            print("Logic intact")
            
            
    return None
"""

    # --- FILE 3: The Fake Folder/File (Should be ignored) ---
    # This is a hidden file or non-py file
    
    with open(root / "main.py", "w") as f: f.write(file1_content)
    with open(sub_dir / "utils.py", "w") as f: f.write(file2_content)
    with open(hidden_dir / "secret.py", "w") as f: f.write("# Secret ignored code")
    with open(root / "README.txt", "w") as f: f.write("# This is a text file, not python")

    print(f"Created messy project at: {root.resolve()}")

if __name__ == "__main__":
    create_messy_project()