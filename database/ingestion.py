
import re
import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

CSV_PATH = BASE_DIR / "data" / "raw" / "superstore.csv"
DB_PATH = BASE_DIR / "data" / "business.db"


def normalize_column(column):
    column = column.strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", column).strip("_")


def ingest_data():
    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {CSV_PATH}"
        )

    print("Loading dataset...")

    try:
        df = pd.read_csv(CSV_PATH, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(CSV_PATH, encoding="cp1252")

    # Normalize column names
    df.columns = [
        normalize_column(col) for col in df.columns
    ]

    # Remove duplicate rows
    df = df.drop_duplicates()

    # Standardize date columns
    for column in ["order_date", "ship_date"]:
        if column in df.columns:
            df[column] = pd.to_datetime(
                df[column],
                format="mixed",
                errors="raise"
            ).dt.strftime("%Y-%m-%d")

    # Store data in SQLite
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        df.to_sql(
            "orders",
            conn,
            if_exists="replace",
            index=False
        )

    print("\nDatabase created successfully!")
    print(f"Database: {DB_PATH}")
    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    print(f"\nAvailable columns:\n{list(df.columns)}")


if __name__ == "__main__":
    ingest_data()
