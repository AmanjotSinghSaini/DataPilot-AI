"""Offline graph integration tests. Run in your existing project/venv after merging."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from database.workspace import create_database
from graph.workflow import run_workflow, resume_workflow, get_pending_approval

class ApprovalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch("database.workspace.WORKSPACES_DIR", Path(tmp.name)):
            self.db,_ = create_database([("Employees.csv",b"Department,Salary\nIT,500\nHR,300\n")])
        self.thread = uuid4().hex
        for name,value in [
            ("graph.nodes.classify_question", {"route":"sql","reasoning":"Numerical",
             "standalone_question":"Total salary","sql_question":"Total salary","rag_question":""}),
            ("graph.hitl.generate_sql", "SELECT SUM(salary) AS total FROM data_employees"),
            ("graph.hitl.generate_answer", "Total salary is 800."),
        ]:
            p = patch(name,return_value=value)
            p.start()
            self.addCleanup(p.stop)

    def begin(self):
        return run_workflow("Total salary", thread_id=self.thread,
                            require_approval=True, database_path=self.db, collection_name=None)

    def test_pause_and_resume(self):
        result = self.begin()
        self.assertIsNotNone(get_pending_approval(self.thread))
        self.assertFalse(result.get("sql_result"))
        result = resume_workflow({"action":"approve"},self.thread)
        self.assertTrue(result["success"])
        self.assertEqual(result["data"],[{"total":800}])
        self.assertIsNone(get_pending_approval(self.thread))

    def test_reject(self):
        self.begin()
        result = resume_workflow({"action":"reject"},self.thread)
        self.assertEqual(result["approval_status"],"rejected")
        self.assertFalse(result.get("data"))

    def test_invalid_edit(self):
        self.begin()
        result = resume_workflow({"action":"edit","sql":"DROP TABLE data_employees"},self.thread)
        self.assertEqual(result["approval_status"],"failed")
        self.assertFalse(result.get("data"))

    def test_valid_edit(self):
        self.begin()
        result = resume_workflow({"action":"edit","sql":"SELECT COUNT(*) AS n FROM data_employees"},self.thread)
        self.assertEqual(result["approval_status"],"edited")
        self.assertEqual(result["data"],[{"n":2}])

if __name__ == "__main__":
    unittest.main()
