"""Immutable local database snapshots for uploaded spreadsheets."""
import io
import re
import sqlite3
from pathlib import Path
from uuid import uuid4
from contextlib import closing

import pandas as pd
from database.connection import BASE_DIR, get_connection
from database.schema import get_allowed_tables

WORKSPACES_DIR = BASE_DIR / "data" / "workspaces"
MAX_FILES = 8
MAX_BYTES = 25 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 200

def slug(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")

def unique_names(values, prefix="column"):
    used = set()
    names = []
    for n, value in enumerate(values, 1):
        base = (slug(value) or f"{prefix}_{n}")[:60]
        if base[0].isdigit():
            base = prefix + "_" + base
        name, i = base, 2
        while name in used:
            name = f"{base}_{i}"
            i += 1
        names.append(name)
        used.add(name)
    return names

def read_upload(name, content):
    if len(content) > MAX_BYTES:
        raise ValueError(f"{name}: maximum file size is 25 MB.")
    ext = Path(name).suffix.lower()
    if ext == ".csv":
        try:
            df = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig", nrows=MAX_ROWS+1)
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(content), encoding="cp1252", nrows=MAX_ROWS+1)
    elif ext == ".xlsx":
        df = pd.read_excel(io.BytesIO(content), sheet_name=0, nrows=MAX_ROWS+1)
    else:
        raise ValueError("Only CSV and XLSX files are supported.")
    if df.empty or len(df) > MAX_ROWS or len(df.columns) > MAX_COLUMNS:
        raise ValueError(f"{name}: provide 1–{MAX_ROWS:,} rows and at most {MAX_COLUMNS} columns.")
    # Keep duplicates and missing values: dropping them alters actual business totals.
    df.columns = unique_names(df.columns)
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
    return df

def create_database(uploads):
    """uploads: iterable of (original filename, bytes). Return path + file metadata."""
    uploads = list(uploads)
    if not 1 <= len(uploads) <= MAX_FILES:
        raise ValueError(f"Select between 1 and {MAX_FILES} spreadsheets.")
    if sum(len(content) for _, content in uploads) > 50 * 1024 * 1024:
        raise ValueError("Combined spreadsheet size cannot exceed 50 MB.")
    folder = WORKSPACES_DIR / uuid4().hex
    folder.mkdir(parents=True)
    path = folder / "business.db"
    names = unique_names(["data_" + Path(name).stem for name, _ in uploads], "data")
    metadata = []
    try:
        with closing(sqlite3.connect(path)) as conn, conn:
            for (name, content), table in zip(uploads, names):
                frame = read_upload(name, content)
                frame.to_sql(table, conn, index=False, if_exists="fail")
                metadata.append({"file": name, "table": table, "rows": len(frame),
                                 "columns": len(frame.columns),
                                 "missing_cells": int(frame.isna().sum().sum())})
    except Exception:
        path.unlink(missing_ok=True)
        folder.rmdir()
        raise
    return str(path.resolve()), metadata

def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'

def table_profile(database_path, table_name):
    if table_name not in get_allowed_tables(database_path):
        raise ValueError("Unknown table.")
    table = quote_identifier(table_name)
    with get_connection(database_path) as conn:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        preview = pd.read_sql_query(f"SELECT * FROM {table} LIMIT 100", conn)
        types = [dict(row) for row in conn.execute(
            "SELECT name, type FROM pragma_table_info(?)", (table_name,)
        )]
    return {"rows": count, "columns": len(types), "types": types, "preview": preview}
