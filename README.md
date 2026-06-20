# PyDistill

**PyDistill** is a professional-grade Python source code utility designed to surgically refine scripts by removing non-functional clutter while preserving core logic and structural integrity. Leveraging a tokenizer-based approach, the tool accurately distinguishes between actual comments and string literals to eliminate redundant white lines and annotations without introducing syntax errors. Beyond simple cleanup, PyDistill offers layered transformation capabilities, allowing users to apply structural minification and local variable obfuscation to reduce file size and protect internal logic, all while ensuring that global interfaces remain accessible and fully callable for production deployment.

---

## Features

* **Tokenizer-Based**: Uses Python's internal lexer to distinguish between comments and strings, ensuring content like `#` inside a string is never mistaken for a comment.
* **Safety First**: Performs an "Atomic Backup" (creating an `_Original` suffix) and uses temporary file buffers to ensure original files are only overwritten upon a successful "clean" run.
* **Indentation Safe**: Uses exact column tracking to preserve significant whitespace and code structure.
* **Bulletproof**:
* **Shebang Preservation**: Detects and preserves `#!` lines at the start of scripts.
* **Auto-Encoding**: Automatically detects file encoding (e.g., UTF-8, Latin-1) to prevent corruption.
* **Smart Skipping**: Automatically ignores hidden folders (starting with `.`) and system directories (starting with `__`) like `.git`, `.vscode`, and `__pycache__`.
* **Dry-Run Mode**: Uses a test argument to log intended changes without modifying any files.
* **Version Guarded**: Built-in checks to prevent execution on unsupported Python environments.

---

## Installation

PyDistill requires **Python 3.9 or Higher. Advanced features (Minification and Obfuscation) require the `python-minifier` package.

```bash
# To Install
pip install .
# This adds the distill command to your system path.
# Compiles and moves the package to sites

```

# Uninstall

```bash
# This removes PyDistill and the distill command from your environment
pip uninstall pydistill

```

## Development Mode

```bash
# To continue development of PyDistill
pip install -e .
# this allows you to edit the project itself without moving the folder to environment site_packages

```

### Clean-up Checklist

If you want to fully "reset" your directory after uninstallation, you may also want to manually delete the following generated folders:

1. **`src/pydistill.egg-info`**: This folder contains metadata created by `pip` during the installation process.
2. **`__pycache__`**: Any cached bytecode folders created when you ran the script.
3. **`.pytest_cache`**: Created by `pytest` during your recent test run.

If you ever want to use it again, you can simply navigate back to that root folder and run `pip install -e .` once more to restore the `distill` command.

## Testing

To verify PyDistill in a sandbox environment:

```bash
# Install pytest for running tests
pip install pytest

```

1. Generate a messy test structure: `python setup_test_env.py`.
2. Run unit tests: `pytest test_pydistill.py`.

---

## Usage

PyDistill treats arguments as independent, additive toggles. If run without flags, it performs a **Standard Clean** (removing comments and redundant white lines).

### Command Syntax

```bash
distill [FLAGS] [PATHS]

```

### Options

| Flag | Long Flag | Description |
| --- | --- | --- |
| `-x` | `--docstrings` | Removes triple-quote `"""` or `'''` docstrings. |
| `-m` | `--minify` | Structural minification: shrinks code, combines imports, and removes type hints. |
| `-o` | `--obfuscate` | Scrambles local variable names while keeping global interfaces intact. |
| `--remove-hints` | | Specifically remove type hints. |
| `--remove-pass` | | Specifically remove `pass` statements. |
| `--combine-imports` | | Specifically combine imports. |
| `--keep-blank-lines` | | Prevent removal of empty lines. |
| `--keep-comments` | | Prevent removal of comments. |
| `-t` | `--test` | **Dry-Run**: Preview operations and logs without modifying files. |
| `-v` | `--verbose` | Enable detailed logging, including files with no changes. |
| `-h` | `--help` | Show the help menu and usage examples. |

---

## Examples

**1. Standard Cleanup**
Removes all comments and empty lines from a directory and its subdirectories:

```bash
distill ./my_project

```

**2. Production Build (Minify + Obfuscate)**
Shrinks file structure and scrambles internal logic for a specific file:

```bash
distill -m -o script.py

```

**3. Preview a Deep Clean**
Check what would happen if you removed docstrings from a project without actually saving changes:

```bash
distill -x -t ./src_folder

```

---

## Technical Notes

* **Logic Integrity**: PyDistill is conservative. It only deletes a line if it is entirely empty or consists solely of whitespace/comments (unless `--keep-blank-lines` or `--keep-comments` is used).
* **Smart Docstring Removal**: The `-x` flag uses AST analysis to only remove actual docstrings, preserving other triple-quoted strings.
* **Atomic Backups**: Creates a backup at `[stem]_Original[suffix]` before modification.
* **Layered Processing**: Arguments are processed in a pipeline: Tokenizer Clean → Minification → Obfuscation.
* **Feedback**: Upon completion, the script provides a final summary including the number of **Files Modified** and total **Lines Purged**.
