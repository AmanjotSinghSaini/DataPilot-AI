"""Local tests for dynamic ingestion, workspace isolation and SQL guardrails."""
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from importlib.util import find_spec

import pandas as pd
from database.workspace import create_database, table_profile
from database.schema import get_allowed_tables, get_database_schema
from database.connection import get_connection

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch("database.workspace.WORKSPACES_DIR", Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.first, _ = create_database([("Sales 2026.csv", b"Region,Total Sales\nNorth,100\nSouth,200\nSouth,200\n")])
        self.second, _ = create_database([("Employees.csv", b"Department,Salary\nIT,500\nHR,300\n")])

    def test_dynamic_schema_and_duplicates_preserved(self):
        self.assertEqual(get_allowed_tables(self.first), {"data_sales_2026"})
        self.assertIn("total_sales", get_database_schema(self.first))
        self.assertEqual(table_profile(self.first, "data_sales_2026")["rows"], 3)

    def test_independent_workspaces(self):
        self.assertNotEqual(self.first, self.second)
        self.assertEqual(get_allowed_tables(self.second), {"data_employees"})
        with get_connection(self.first) as conn:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("SELECT * FROM data_employees")

    def test_excel_upload(self):
        file = io.BytesIO()
        pd.DataFrame({"Product ID":[1, 2],"Cost":[10,20]}).to_excel(file,index=False)
        path, _ = create_database([("Inventory.xlsx",file.getvalue())])
        self.assertEqual(table_profile(path,"data_inventory")["rows"], 2)

    def test_readonly_connection(self):
        with get_connection(self.first) as conn:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM data_sales_2026")

    @unittest.skipUnless(find_spec("sqlglot"), "SQLGlot not installed")
    def test_sql_guardrails(self):
        from tools.sql_tools import execute_sql
        self.assertEqual(execute_sql("SELECT COUNT(*) AS total FROM data_sales_2026",
                                      database_path=self.first)["rows"], [{"total":3}])
        self.assertEqual(execute_sql("SELECT SUM(total_sales) AS sales FROM data_sales_2026",
                                      database_path=self.first)["rows"], [{"sales":500}])
        for query in ("DROP TABLE data_sales_2026", "SELECT * FROM data_employees",
                      "SELECT * FROM sqlite_master", "SELECT 1; SELECT 2",
                      "SELECT * FROM pragma_table_info('data_sales_2026')"):
            with self.assertRaises(Exception):
                execute_sql(query, database_path=self.first)

if __name__ == "__main__":
    unittest.main()
