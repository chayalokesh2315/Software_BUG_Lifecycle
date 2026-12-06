import os
import tempfile
import unittest
import zipfile
from app.scanner import safe_extract, _python_ast_findings, group_findings

class ScannerTests(unittest.TestCase):
    def test_rejects_zip_slip(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = os.path.join(tmp, "bad.zip")
            dest = os.path.join(tmp, "out")
            os.mkdir(dest)
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("../outside.txt", "nope")
            with self.assertRaises(ValueError):
                safe_extract(archive, dest)
            self.assertFalse(os.path.exists(os.path.join(tmp, "outside.txt")))

    def test_detects_python_syntax_error(self):
        findings = _python_ast_findings("broken.py", "def broken(:\n    pass\n")
        self.assertEqual(findings[0]["rule"], "syntax-error")
        self.assertEqual(findings[0]["severity"], "Critical")

    def test_groups_findings_by_rule_and_file(self):
        items = [
            dict(rule="todo-marker", file="a.py", line=2, severity="Low", title="TODO", description="todo", suggestion="fix"),
            dict(rule="todo-marker", file="a.py", line=5, severity="Low", title="TODO", description="todo", suggestion="fix"),
        ]
        grouped = group_findings(items)
        self.assertEqual(len(grouped), 1)
        self.assertIn("2, 5", grouped[0]["description"])

if __name__ == "__main__":
    unittest.main()
