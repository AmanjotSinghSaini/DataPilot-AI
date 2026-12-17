import sqlite3
import time

from database.connection import get_connection
from database.query_validator import validate_sql
from database.schema import get_allowed_tables

def execute_sql(query: str, max_rows: int = 200, database_path=None):
    safe_query = validate_sql(query, database_path)
    allowed = {name.lower() for name in get_allowed_tables(database_path)}
    start = time.perf_counter()
    max_rows = min(max(int(max_rows), 1), 200)
    def authorize(action, arg1, arg2, db, trigger):
        if action == sqlite3.SQLITE_READ:
            return (sqlite3.SQLITE_OK if (db == "main" or (db is None and not arg2)) and (arg1 or "").lower() in allowed
                    else sqlite3.SQLITE_DENY)
        if action == sqlite3.SQLITE_FUNCTION:
            if (arg2 or arg1 or "").lower() in {"load_extension", "readfile", "writefile", "fts3_tokenizer"}:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    with get_connection(database_path) as conn:
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 * 1024 * 1024)
        conn.set_authorizer(authorize)
        conn.set_progress_handler(lambda: int(time.perf_counter() - start > 5), 10000)
        cursor = conn.execute(safe_query)
        columns = [item[0] for item in cursor.description]
        # Preserve distinct columns even when a generated query reuses aliases.
        unique = []
        for column in columns:
            label, suffix = column, 2
            while label in unique:
                label = f"{column}_{suffix}"
                suffix += 1
            unique.append(label)
        rows = cursor.fetchmany(max_rows + 1)
        results = [dict(zip(unique, tuple(row))) for row in rows[:max_rows]]
    return {
        "sql_query": safe_query, "columns": unique, "rows": results,
        "row_count": len(results), "truncated": len(rows) > max_rows,
        "execution_time": round(time.perf_counter() - start, 4),
    }

if __name__ == "__main__":
    print(execute_sql("SELECT region, SUM(sales) AS total_sales FROM orders GROUP BY region"))
