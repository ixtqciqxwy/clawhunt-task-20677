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
        banned = {"os", "subprocess", "socket", "shutil", "pathlib"}
        # The application needs environment and fixture path access in the
        # composition modules, so those two names are handled by file scope.
        allowed = (sys.stdlib_module_names - banned) | {"pg8000", "redis", "buoyops"}
        scoped = {"main.py": {"os"}, "seed_data.py": {"pathlib"}, "cache.py": {"os"}, "repository.py": {"os"}}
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
                    if name not in allowed and name not in scoped.get(path.name, set()):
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
            text = path.read_text(encoding="utf-8")
            lowered = text.lower()
            for marker in forbidden_paths:
                if marker in lowered:
                    findings.append(f"{path.name}:{marker}")
            for phrase in forbidden_phrases:
                if phrase in lowered:
                    findings.append(f"{path.name}:{phrase}")
        self.assertEqual(findings, [])

    def test_real_driver_and_server_calls_are_present(self):
        repository = (SOURCE / "repository.py").read_text(encoding="utf-8")
        cache = (SOURCE / "cache.py").read_text(encoding="utf-8")
        http_api = (SOURCE / "http_api.py").read_text(encoding="utf-8")
        self.assertIn("pg8000.dbapi.connect", repository)
        self.assertIn("SELECT 1", repository)
        self.assertIn("redis.Redis", cache)
        for call in ("client.ping()", "client.setex(", "client.get(", "client.delete(", "client.sadd("):
            self.assertIn(call, cache)
        self.assertIn("ThreadingHTTPServer", http_api)
        self.assertGreaterEqual(repository.count("finally:"), 3)
        self.assertGreaterEqual(cache.count("finally:"), 7)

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
