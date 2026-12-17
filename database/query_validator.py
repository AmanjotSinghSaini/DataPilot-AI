import sqlglot
from sqlglot import exp
from database.schema import get_allowed_tables

FORBIDDEN_NODES = {
    "Insert", "Update", "Delete", "Drop", "Create", "Alter",
    "TruncateTable", "Command", "Attach", "Detach", "Pragma",
    "Transaction", "Merge", "Into", "Copy", "Use", "Set",
}

def validate_sql(query: str, database_path=None) -> str:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Empty SQL query.")
    if len(query) > 16000:
        raise ValueError("SQL query is too long.")
    statements = sqlglot.parse(query, read="sqlite")
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise ValueError("Only one read-only SELECT query is allowed.")
    statement = statements[0]
    if any(type(node).__name__ in FORBIDDEN_NODES for node in statement.walk()):
        raise ValueError("Unsafe SQL operation detected.")
    allowed = {name.lower() for name in get_allowed_tables(database_path)}
    ctes = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}
    for table in statement.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise ValueError("Table-valued functions are not allowed.")
        if table.catalog or (table.db and table.db.lower() != "main"):
            raise ValueError("Only the current database is allowed.")
        if table.name.lower() not in allowed | ctes:
            raise ValueError(f"Unauthorized table: {table.name}")
    return statement.sql(dialect="sqlite")
