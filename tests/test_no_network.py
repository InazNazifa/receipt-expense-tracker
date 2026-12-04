"""AC33: the app's own code makes no outbound network calls. Checked by reading every
import in app.py and src/: no networking module is imported anywhere."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NETWORK_MODULES = {"socket", "ssl", "http", "urllib", "urllib3", "requests", "httpx",
                   "aiohttp", "smtplib", "ftplib", "poplib", "imaplib", "telnetlib",
                   "xmlrpc", "websocket", "websockets"}


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and getattr(node.func, "id", "") == "__import__":
            names.add("__import__")  # dynamic imports would hide a module from this check
    return names


def test_no_network_imports_in_app_or_src():
    files = [ROOT / "app.py", *sorted((ROOT / "src").rglob("*.py"))]
    assert len(files) > 5
    found = {f.name: imported_modules(f) & (NETWORK_MODULES | {"__import__"}) for f in files}
    assert {name: mods for name, mods in found.items() if mods} == {}


def test_the_check_catches_a_network_import(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import urllib.request\nfrom http import client\n", encoding="utf-8")
    assert imported_modules(bad) & NETWORK_MODULES == {"urllib", "http"}


def test_usage_statistics_are_off():
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "gatherUsageStats = false" in config
