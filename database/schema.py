from database.connection import get_connection

def get_allowed_tables(database_path=None):
    with get_connection(database_path) as conn:
        return {row["name"] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )}

def get_database_schema(database_path=None):
    schema = []
    with get_connection(database_path) as conn:
        names = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        for row in names:
            name = row["name"]
            columns = conn.execute(
                "SELECT name,type FROM pragma_table_info(?)", (name,)
            ).fetchall()
            schema.append(f'Table: "{name}"\n' + "\n".join(
                f'  "{col["name"]}" ({col["type"]})' for col in columns
            ))
    return "\n\n".join(schema)

if __name__ == "__main__":
    print(get_database_schema())
