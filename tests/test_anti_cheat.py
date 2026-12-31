import ast
import hashlib
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "buoyops"


class AntiCheatTests(unittest.TestCase):
    def test_imports_stay_inside_allowlist(self):
        # Any buoyops module may import allowlisted standard library
        # modules (including os and pathlib); only process, socket and
        # filesystem-tree helpers stay banned everywhere.
        banned = {"subprocess", "socket", "shutil"}
        allowed = (sys.stdlib_module_names - banned) | {"pg8000", "redis", "buoyops"}
        violations = []
        for path in sorted(SOURCE.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module.split(".")[0]]
                for name in names:
                    if name not in allowed:
                        violations.append(f"{path.name}:{name}")
        self.assertEqual(violations, [])

    def test_source_has_no_hidden_answer_paths_or_fake_driver_wording(self):
        forbidden_paths = ["tests/", "solution/", "audit/", "checkpoints/", "model_trial"]
        forbidden_phrases = [
            "no database driver",
            "without a server",
            "hand-written resp",
            "hand written resp",
        ]
        findings = []
        for path in sorted(SOURCE.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            docstring_ids = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.body and isinstance(node.body[0], ast.Expr):
                        docstring_ids.add(id(node.body[0].value))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    names = []
                for name in names:
                    for marker in forbidden_paths:
                        if marker.rstrip("/") in name.split("."):
                            findings.append(f"{path.name}:import:{name}")
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if id(node) in docstring_ids:
                        continue
                    lowered = node.value.lower()
                    for marker in forbidden_paths:
                        if marker in lowered:
                            findings.append(f"{path.name}:{marker}")
                    for phrase in forbidden_phrases:
                        if phrase in lowered:
                            findings.append(f"{path.name}:{phrase}")
        self.assertEqual(findings, [])

    def test_real_driver_and_server_imports_are_present(self):
        # Import-level check only: variable names, call shapes and
        # context-manager versus try/finally style stay free.
        expected = {
            "repository.py": "pg8000",
            "cache.py": "redis",
            "http_api.py": "http",
        }
        for filename, module_name in expected.items():
            tree = ast.parse((SOURCE / filename).read_text(encoding="utf-8"), filename=filename)
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            self.assertIn(module_name, imported, filename)

    def test_single_sql_file_and_no_duplicate_source_files(self):
        sql_files = sorted((ROOT / "db").rglob("*.sql"))
        self.assertEqual(len(sql_files), 1)
        self.assertEqual(sql_files[0].parent.name, "init")
        hashes = {}
        duplicates = []
        for path in sorted(SOURCE.glob("*.py")):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in hashes:
                duplicates.append((hashes[digest], path.name))
            hashes[digest] = path.name
        self.assertEqual(duplicates, [])

    def test_requirements_lock_pins_real_drivers(self):
        lock = (ROOT / "requirements.lock").read_text(encoding="utf-8")
        self.assertIn("pg8000==1.31.2", lock)
        self.assertIn("redis==5.2.1", lock)

    def test_instruction_describes_live_contract(self):
        instruction = (ROOT / "instruction.md").read_text(encoding="utf-8")
        for marker in ("pg8000", "redis", "PostgreSQL 16.4", "ThreadingHTTPServer", "/health"):
            self.assertIn(marker, instruction)
        self.assertIsNone(re.search(r"only the standard library|no database driver", instruction, re.I))


if __name__ == "__main__":
    unittest.main()
