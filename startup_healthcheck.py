import ast
import importlib
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
print("=" * 62)
print("BOOK SCANNER SUITE — PRE-FLIGHT STARTUP HEALTHCHECK")
print("=" * 62)

# 1. Verify Python dependencies
REQUIRED_PKGS = [
    ("PySide6", "PySide6"),
    ("spacy", "spacy"),
    ("sentence_transformers", "sentence-transformers"),
    ("networkx", "networkx"),
    ("matplotlib", "matplotlib"),
    ("scipy", "scipy"),
    ("bs4", "beautifulsoup4"),
]
for mod_name, pip_name in REQUIRED_PKGS:
    try:
        importlib.import_module(mod_name)
        print(f"  [PKG OK]   {mod_name}")
    except ImportError:
        print(f"  [INSTALL]  Missing {mod_name} -> installing {pip_name}...")
        subprocess.run([sys.executable, "-m", "pip", "install", pip_name], check=False)

# 2. Verify AST syntax of all .py modules
bad_files = []
for pf in sorted(BASE.glob("*.py")):
    try:
        ast.parse(pf.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        bad_files.append(f"{pf.name} (line {exc.lineno})")
print(f"  [AST OK]   All {len(list(BASE.glob('*.py')))} modules verified" if not bad_files else f"  [AST ERR]  {bad_files}")

# 3. Verify SQLite WAL mode & cache status
db_p = BASE / "books_library.db"
with sqlite3.connect(db_p) as conn:
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    cnt = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='chapter_digests'").fetchone()
    cached_chs = conn.execute("SELECT COUNT(*) FROM chapter_digests").fetchone() if next(iter(cnt or [0])) else (0,)
print(f"  [DB OK]    books_library.db ready ({next(iter(cached_chs), 0)} cached chapter digests)")

# 4. Wake Ollama daemon if not running & verify models
def _ping_ollama() -> list[str]:
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            import json
            return [m.get("name", "") for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
    except Exception:
        return []

models = _ping_ollama()
if not models:
    ollama_exe = Path.home() / "AppData" / "Local" / "Programs" / "Ollama" / "ollama.exe"
    if ollama_exe.exists():
        print("  [OLLAMA]   Waking local Ollama server...")
        subprocess.Popen([str(ollama_exe), "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        for _ in range(6):
            time.sleep(1.0)
            models = _ping_ollama()
            if models:
                break
print(f"  [LLM OK]   Active Ollama Models: {models}" if models else "  [LLM WARN] Ollama offline (Deterministic mode ready)")
print("=" * 62)
