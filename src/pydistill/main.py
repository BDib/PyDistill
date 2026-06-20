import os
import io
import sys
import tokenize
import argparse
import tempfile
import shutil
import logging
import ast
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
if not logging.getLogger().handlers:
    logging.basicConfig(
        level=logging.INFO,
        format='%(message)s',
        handlers=[logging.StreamHandler(sys.stdout)]
    )
logger = logging.getLogger("PyDistill")

class PyDistill:
    def __init__(self, removing_docstrings=False, dry_run=False, minify=False, obfuscate=False, verbose=False,
                 remove_hints=False, remove_pass=False, combine_imports=False,
                 keep_blank_lines=False, keep_comments=False):
        self.target_extensions = [".py"]
        self.skip_prefixes = (".", "__")
        self.removing_docstrings = removing_docstrings
        self.dry_run = dry_run
        self.minify = minify
        self.obfuscate = obfuscate
        self.verbose = verbose # Restored: For detailed logging control

        # Granular Options
        self.remove_hints = remove_hints or minify
        self.remove_pass = remove_pass or minify
        self.combine_imports = combine_imports or minify
        self.keep_blank_lines = keep_blank_lines
        self.keep_comments = keep_comments

        self.rewritten_files = 0
        self.rm_lines_sum = 0

    def process(self, path_str):
        path_obj = Path(path_str)
        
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
        else:
            # If it's a symlink, we should check if it points to a file and if we want to follow it.
            # But the requirement was to NOT follow symlinks for safety.
            if path_obj.is_symlink():
                logger.warning(f"[SKIP SYMLINK]: {path_obj.name}")
                return

            if path_obj.is_file() and path_obj.suffix in self.target_extensions:
                if not self.dry_run: self._create_backup(path_obj, False)
                self._process_single_file(path_obj)
            elif path_obj.is_file():
                logger.warning(f"[SKIP]: {path_obj.name} is not a supported .py file.")

    def _create_backup(self, path_obj, is_dir):
        try:
            # Unified Naming: [stem]_Original[suffix]
            backup_name = f"{path_obj.stem}_Original{path_obj.suffix}"
            backup_path = path_obj.parent / backup_name
            
            if backup_path.exists():
                if backup_path.is_dir(): shutil.rmtree(backup_path)
                else: os.remove(backup_path)
            
            if is_dir: shutil.copytree(path_obj, backup_path)
            else: shutil.copy2(path_obj, backup_path)
            if self.verbose: logger.info(f"[BACKUP]: Created at {backup_name}")
        except Exception as e:
            logger.error(f"[FATAL]: Backup failed: {e}")
            sys.exit(1)

    def _process_directory(self, folder_path):
        try:
            for entry in os.scandir(folder_path):
                # Security: skip symlinks to avoid infinite loops or out-of-scope modifications
                if entry.is_symlink():
                    if self.verbose: logger.info(f"  [SKIP SYMLINK]: {entry.name}")
                    continue

                if entry.is_dir() and not entry.name.startswith(self.skip_prefixes):
                    self._process_directory(Path(entry.path))
                elif entry.is_file() and entry.name.endswith(".py"):
                    self._process_single_file(Path(entry.path))
        except Exception as e:
            logger.error(f"[ERROR]: Failed to scan directory {folder_path}: {e}")

    def _process_single_file(self, file_path):
        try:
            with open(file_path, 'rb') as f:
                encoding, _ = tokenize.detect_encoding(f.readline)
            with open(file_path, 'r', encoding=encoding) as f:
                source = f.read()

            # Stage 1: Standard Distillation
            distilled_code = self._distill(source)

            # Stage 2: Advanced Layers
            if self.minify or self.obfuscate or self.remove_hints or self.remove_pass or self.combine_imports:
                distilled_code = python_minifier.minify(
                    distilled_code,
                    remove_annotations=self.remove_hints,
                    remove_literal_statements=self.removing_docstrings,
                    combine_imports=self.combine_imports,
                    hoist_literals=self.minify,
                    rename_globals=False,
                    rename_locals=self.obfuscate,
                    remove_pass=self.remove_pass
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

    def _get_docstring_positions(self, source):
        """Returns a set of (start_line, start_col) for all docstrings in the source."""
        docstring_positions = set()
        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)):
                    docstring = ast.get_docstring(node, clean=False)
                    if docstring is not None:
                        # Find the first statement if it's a Constant string
                        body = node.body
                        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                            doc_node = body[0].value
                            docstring_positions.add((doc_node.lineno, doc_node.col_offset))
        except Exception:
            pass # Fallback to empty if parsing fails
        return docstring_positions

    def _distill(self, source):
        result = []
        docstring_positions = self._get_docstring_positions(source) if self.removing_docstrings else set()

        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
        last_lineno, last_col = -1, 0

        for tok_type, tok_string, (srow, scol), (erow, ecol), line in tokens:
            # Preserve Shebang
            if srow == 1 and tok_type == tokenize.COMMENT and tok_string.startswith("#!"):
                result.append(tok_string)
                last_lineno, last_col = erow, ecol
                continue

            # Remove Comments
            if tok_type == tokenize.COMMENT and not self.keep_comments:
                continue

            # Selective Docstring Removal
            if self.removing_docstrings and tok_type == tokenize.STRING:
                if (srow, scol) in docstring_positions:
                    continue

            # Preserve significant whitespace
            if srow > last_lineno:
                last_col = 0
            if scol > last_col:
                result.append(" " * (scol - last_col))

            result.append(tok_string)
            last_lineno, last_col = erow, ecol

        full_text = "".join(result)
        # Final cleanup of empty lines
        if self.keep_blank_lines:
            lines = [l.rstrip() for l in full_text.splitlines()]
        else:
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

    # Granular Options
    granular = parser.add_argument_group("Granular Options")
    granular.add_argument("--remove-hints", action="store_true", help="Specifically remove type hints.")
    granular.add_argument("--remove-pass", action="store_true", help="Specifically remove pass statements.")
    granular.add_argument("--combine-imports", action="store_true", help="Specifically combine imports.")
    granular.add_argument("--keep-blank-lines", action="store_true", help="Prevent removal of empty lines.")
    granular.add_argument("--keep-comments", action="store_true", help="Prevent removal of comments.")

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
        verbose=args.verbose,
        remove_hints=args.remove_hints,
        remove_pass=args.remove_pass,
        combine_imports=args.combine_imports,
        keep_blank_lines=args.keep_blank_lines,
        keep_comments=args.keep_comments
    )

    for p in args.paths:
        distiller.process(p)
    
    # Restored: Enhanced Final Statistics
    logger.info("\n--- Final Statistics ---")
    logger.info(f"Files Modified: {distiller.rewritten_files}")
    logger.info(f"Lines Purged:   {distiller.rm_lines_sum}")

if __name__ == "__main__":
    main()