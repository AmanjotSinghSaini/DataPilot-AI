"""Rebuild only missing demo assets on a fresh cloud installation."""
from functools import lru_cache
from pathlib import Path
from threading import RLock

_LOCK=RLock()

@lru_cache(maxsize=1)
def _prepare():
    from database.connection import DB_PATH
    from rag.vector_store import get_collection_count, COLLECTION_NAME
    warnings=[]
    root=Path(__file__).resolve().parents[1]
    if not DB_PATH.is_file() and (root/"data/raw/superstore.csv").is_file():
        try:
            from database.ingestion import ingest_data
            ingest_data()
        except Exception as exc:
            warnings.append(f"Demo SQL setup failed: {exc}")
    try:
        if not get_collection_count(COLLECTION_NAME):
            folder=root/"data/documents"
            if folder.is_dir() and any(p.suffix.lower() in {".pdf",".txt"} for p in folder.iterdir()):
                from index_documents import build_index
                build_index()
    except Exception as exc:
        warnings.append(f"Demo document setup failed: {exc}")
    return warnings

def prepare_demo():
    with _LOCK:
        return _prepare()
