import os
import io
import sys
import tokenize
import argparse
import tempfile
import shutil
import logging
import subprocess
from pathlib import Path

# --- 1. Version Guard ---
# Restored: Ensures the script only runs on compatible Python versions
if sys.version_info < (3, 9):
    print(f"[FATAL]: PyDistill requires Python 3.9+. Current: {sys.version.split()[0]}")
    sys.exit(1)

# Advanced features require python-minifier
try:
    import python_minifier
except ImportError:
    python_minifier = None

# Configure Logger
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("PyDistill")

class PyDistill:
    def __init__(self, removing_docstrings=False, dry_run=False, minify=False, obfuscate=False, verbose=False):
        self.target_extensions = [".py"]
        self.skip_prefixes = (".", "__")
        self.removing_docstrings = removing_docstrings
        self.dry_run = dry_run
        self.minify = minify
        self.obfuscate = obfuscate
        self.verbose = verbose # Restored: For detailed logging control
        self.rewritten_files = 0
        self.rm_lines_sum = 0

    def process(self, path_str):
        path_obj = Path(path_str).resolve()
        
        if not path_obj.exists():
            logger.error(f"[ERROR]: Path not found: {path_str}")
            return

        # Restored: Clear dependency error messaging
        if (self.minify or self.obfuscate) and python_minifier is None:
            logger.error("[ERROR]: Minification/Obfuscation requires 'python-minifier'.")
            logger.info("Install it via: pip install python-minifier")
            return

        logger.info(f"--- PyDistill: {path_obj.name} ---")
        if self.dry_run: logger.info("[MODE]: Dry-Run (Preview only)")
        
        # Restored: Active flag feedback
        active_toggles = []
        if self.removing_docstrings: active_toggles.append("Docstrings")
        if self.minify: active_toggles.append("Minify")
        if self.obfuscate: active_toggles.append("Obfuscate")
        logger.info(f"[FLAGS ACTIVE]: {', '.join(active_toggles) if active_toggles else 'Standard Clean'}")

        if path_obj.is_dir():
            if not self.dry_run: self._create_backup(path_obj, True)
            self._process_directory(path_obj)
        elif path_obj.is_file():
            if path_obj.suffix in self.target_extensions:
                if not self.dry_run: self._create_backup(path_obj, False)
                self._process_single_file(path_obj)
            else:
                logger.warning(f"[SKIP]: {path_obj.name} is not a supported .py file.")

    def _create_backup(self, path_obj, is_dir):
        try:
            suffix = "_Original" if is_dir else f"-Original{path_obj.suffix}"
            backup_name = f"{path_obj.name if is_dir else path_obj.stem}{suffix}"
            backup_path = path_obj.parent / backup_name
            
            if backup_path.exists():
                if is_dir: shutil.rmtree(backup_path)
                else: os.remove(backup_path)
            
            if is_dir: shutil.copytree(path_obj, backup_path)
            else: shutil.copy2(path_obj, backup_path)
            if self.verbose: logger.info(f"[BACKUP]: Created at {backup_name}")
        except Exception as e:
            logger.error(f"[FATAL]: Backup failed: {e}")
            sys.exit(1)

    def _process_directory(self, folder_path):
        for entry in os.scandir(folder_path):
            if entry.is_dir() and not entry.name.startswith(self.skip_prefixes):
                self._process_directory(Path(entry.path))
            elif entry.is_file() and entry.name.endswith(".py"):
                self._process_single_file(Path(entry.path))

    def _process_single_file(self, file_path):
        try:
            with open(file_path, 'rb') as f:
                encoding, _ = tokenize.detect_encoding(f.readline)
            with open(file_path, 'r', encoding=encoding) as f:
                source = f.read()

            # Stage 1: Standard Distillation
            distilled_code = self._distill(source)

            # Stage 2: Advanced Layers
            if self.minify or self.obfuscate:
                distilled_code = python_minifier.minify(
                    distilled_code,
                    remove_annotations=True,
                    remove_literal_statements=self.removing_docstrings,
                    combine_imports=self.minify,
                    hoist_literals=self.minify,
                    rename_globals=False,
                    rename_locals=self.obfuscate,
                    remove_pass=True
                )

            if distilled_code.strip() != source.strip():
                if not self.dry_run:
                    fd, tmp_path = tempfile.mkstemp()
                    with os.fdopen(fd, 'w', encoding=encoding) as tmp:
                        tmp.write(distilled_code)
                    shutil.copyfile(tmp_path, file_path)
                    os.remove(tmp_path)
                
                self.rewritten_files += 1
                logger.info(f"  [OK]: {file_path.name}")
            else:
                # Restored: Only logs no-change if verbose is on
                if self.verbose: logger.info(f"  [NO CHANGE]: {file_path.name}")
        except Exception as e:
            logger.error(f"  [ERROR]: Could not process {file_path.name}: {e}")

    def _distill(self, source):
        result = []
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        last_lineno, last_col = -1, 0
        for tok_type, tok_string, (srow, scol), (erow, ecol), line in tokens:
            if srow == 1 and tok_type == tokenize.COMMENT and tok_string.startswith("#!"):
                result.append(tok_string)
                last_lineno, last_col = erow, ecol
                continue
            if tok_type == tokenize.COMMENT: continue
            if self.removing_docstrings and tok_type == tokenize.STRING and tok_string.startswith(('"""', "'''")): continue
            if srow > last_lineno: last_col = 0
            if scol > last_col: result.append(" " * (scol - last_col))
            result.append(tok_string)
            last_lineno, last_col = erow, ecol

        full_text = "".join(result)
        lines = [l.rstrip() for l in full_text.splitlines() if l.strip()]
        self.rm_lines_sum += (len(source.splitlines()) - len(lines))
        return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(
        prog="distill",
        description="PyDistill: Professional Python Source Code Refinement.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  distill ./src                    # Standard cleanup
  distill -m -o script.py          # Minify and Obfuscate
  distill -x -t project/           # Dry-run with docstring removal
        """
    )
    
    # Path Arguments
    parser.add_argument("paths", nargs="+", help="Target .py files or directories to distill.")

    # Feature Toggles
    group = parser.add_argument_group("Processing Options")
    group.add_argument("-x", "--docstrings", action="store_true", help="Strip triple-quote docstrings.")
    group.add_argument("-m", "--minify", action="store_true", help="Enable structural minification (requires python-minifier).")
    group.add_argument("-o", "--obfuscate", action="store_true", help="Scramble local variable names (requires python-minifier).")

    # Utility Toggles
    util = parser.add_argument_group("Utility Options")
    util.add_argument("-t", "--test", action="store_true", help="Dry-run: Preview changes without writing to disk.")
    util.add_argument("-v", "--verbose", action="store_true", help="Enable detailed logging.")

    args = parser.parse_args()

    # Restored: Detailed environment header
    logger.info("--- PyDistill: The Python Source Distiller ---")
    logger.info(f"[OS]: {sys.platform} | [PY]: {sys.version.split()[0]}")

    distiller = PyDistill(
        removing_docstrings=args.docstrings,
        dry_run=args.test,
        minify=args.minify,
        obfuscate=args.obfuscate,
        verbose=args.verbose
    )

    for p in args.paths:
        distiller.process(p)
    
    # Restored: Enhanced Final Statistics
    logger.info("\n--- Final Statistics ---")
    logger.info(f"Files Modified: {distiller.rewritten_files}")
    logger.info(f"Lines Purged:   {distiller.rm_lines_sum}")

if __name__ == "__main__":
    main()