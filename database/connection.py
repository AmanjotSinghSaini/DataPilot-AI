from contextlib import contextmanager
from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "business.db"

@contextmanager
def get_connection(database_path=None):
    path = Path(database_path or DB_PATH).resolve()
    if not path.is_file():
        raise FileNotFoundError("No dataset available. Load a dataset first.")
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only=ON")
        yield conn
    finally:
        conn.close()
