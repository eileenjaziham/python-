"""Compatibility launcher for the real project script."""
from pathlib import Path
import runpy
import sys


BACKEND_DIR = Path(__file__).resolve().parents[1] / "movie_analysis" / "backend"
SCRIPT = BACKEND_DIR / "crawl_comments.py"
sys.path.insert(0, str(BACKEND_DIR))
runpy.run_path(str(SCRIPT), run_name="__main__")
