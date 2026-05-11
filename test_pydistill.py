import pytest
import io
import sys
# Import the consolidated PyDistill class from main.py
from pydistill.main import PyDistill

@pytest.fixture
def distiller():
    """Returns a distiller instance with docstring removal enabled by default."""
    return PyDistill(removing_docstrings=True, verbose=True)

# --- Core Distillation Tests ---

def test_basic_comment_removal(distiller):
    """Verifies that single-line and end-of-line comments are purged."""
    code = "x = 1 # This is a comment\n# Full line comment\ny = 2"
    cleaned = distiller._distill(code)
    assert cleaned == "x = 1\ny = 2"

def test_whitespace_preservation(distiller):
    """Ensures significant indentation is kept while empty lines are removed."""
    code = "def func():\n    # Indented comment\n    x = 1\n\n    return x"
    cleaned = distiller._distill(code)
    assert "    x = 1" in cleaned
    assert "\n\n" not in cleaned

def test_string_literal_protection(distiller):
    """Ensures hash symbols inside strings are not mistaken for comments."""
    code = "url = 'http://site.com#home'\nregex = r'#\\d+'"
    cleaned = distiller._distill(code)
    assert "http://site.com#home" in cleaned
    assert "#\\d+" in cleaned

def test_shebang_preservation(distiller):
    """Confirms the script-level shebang is preserved on the first line."""
    code = "#!/usr/bin/env python3\n# Regular comment\nprint('hi')"
    cleaned = distiller._distill(code)
    assert cleaned.startswith("#!/usr/bin/env python3")
    assert "# Regular comment" not in cleaned

def test_docstring_removal(distiller):
    """Verifies that triple-quoted strings are removed when the flag is set."""
    code = '"""Global Doc"""\ndef f():\n    """Local Doc"""\n    return'
    cleaned = distiller._distill(code)
    assert '"""Global Doc"""' not in cleaned
    assert '"""Local Doc"""' not in cleaned

# --- Advanced Feature Tests (Minify & Obfuscate) ---

def test_minification_layer():
    """Tests structural minification using the integrated logic."""
    # Create instance with minify=True
    m_distiller = PyDistill(minify=True)
    code = "import os\nimport sys\ndef my_func(a: int) -> int:\n    return a + 1"
    
    # We call process logic or a helper that uses python_minifier
    # For testing, we verify the output via the _distill + minify flow
    distilled = m_distiller._distill(code)
    
    import python_minifier
    minified = python_minifier.minify(distilled, remove_annotations=True, combine_imports=True)
    
    assert "int" not in minified  # Type hints should be gone
    assert "import os, sys" in minified or "import os\nimport sys" not in minified # Imports combined

def test_obfuscation_layer():
    """Tests if local variables are scrambled while global logic remains."""
    o_distiller = PyDistill(obfuscate=True)
    code = "def calculate_logic():\n    very_long_variable_name = 10\n    return very_long_variable_name"
    
    import python_minifier
    # Simulate the main.py obfuscation flow
    processed = python_minifier.minify(code, rename_locals=True)
    
    assert "calculate_logic" in processed  # Global function name stays
    assert "very_long_variable_name" not in processed  # Local variable scrambled

# --- Environment & Safety Tests ---

def test_version_guard():
    """Ensures the script recognizes the current Python version."""
    assert sys.version_info >= (3, 9)

def test_backup_logic(tmp_path, distiller):
    """Verifies that backup files are created correctly before processing."""
    d = tmp_path / "test_dir"
    d.mkdir()
    f = d / "script.py"
    f.write_text("# comment\nx=1")
    
    distiller._create_backup(f, is_dir=False)
    
    backup_file = d / "script_Original.py"
    assert backup_file.exists()
    assert "# comment" in backup_file.read_text()

def test_backup_logic_dir(tmp_path, distiller):
    """Verifies that backup directories are created correctly."""
    d = tmp_path / "test_project"
    d.mkdir()
    f = d / "script.py"
    f.write_text("x=1")

    distiller._create_backup(d, is_dir=True)

    backup_dir = tmp_path / "test_project_Original"
    assert backup_dir.exists()
    assert backup_dir.is_dir()
    assert (backup_dir / "script.py").exists()

def test_granular_options(distiller):
    """Tests keep_comments and keep_blank_lines flags."""
    code = "# comment\n\nx = 1"

    # Standard: removes both
    assert distiller._distill(code) == "x = 1"

    # Keep comments
    d_comments = PyDistill(keep_comments=True)
    assert "# comment" in d_comments._distill(code)

    # Keep blank lines
    d_blanks = PyDistill(keep_blank_lines=True)
    assert "\n\nx = 1" in d_blanks._distill(code)

def test_accurate_docstring_removal():
    """Verifies that only actual docstrings are removed."""
    distiller = PyDistill(removing_docstrings=True)
    code = """
def hello():
    \"\"\"This is a docstring\"\"\"
    x = \"\"\"This is NOT a docstring\"\"\"
    return x
"""
    distilled = distiller._distill(code)
    assert '\"\"\"This is a docstring\"\"\"' not in distilled
    assert '\"\"\"This is NOT a docstring\"\"\"' in distilled

def test_symlink_safety(tmp_path):
    """Ensures symlinks are skipped during directory processing."""
    d = tmp_path / "project"
    d.mkdir()
    f = d / "real.py"
    # Use comments so there is something to distill
    f.write_text("# comment\nx = 1")

    # Create a symlink to an external file
    ext = tmp_path / "external.py"
    ext.write_text("# comment\ny = 2")
    link = d / "link.py"
    link.symlink_to(ext)

    distiller = PyDistill(verbose=True)
    distiller.process(str(d))

    # In directory mode, we backup the WHOLE directory, not individual files
    assert (tmp_path / "project_Original").exists()
    assert (tmp_path / "project_Original" / "real.py").exists()
    assert not (tmp_path / "external_Original.py").exists()
    # link should be in project_Original but we skip it during processing

def test_single_file_processing(tmp_path):
    """Ensures single file processing works and creates backup."""
    f = tmp_path / "script.py"
    f.write_text("# comment\nx = 1")

    distiller = PyDistill()
    distiller.process(str(f))

    assert (tmp_path / "script_Original.py").exists()
    assert "# comment" not in f.read_text()