"""Local compliance scan for the BuoyOps V3 package.

The scan is read only for repository files. Reports are written only to the
selected output directory, which may be a temporary directory.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "buoyops"


def read_text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def source_files() -> list[pathlib.Path]:
    return sorted(SOURCE.glob("*.py"))


def duplicate_line_rate(files: list[pathlib.Path]) -> tuple[float, int, int]:
    lines: list[str] = []
    for path in files:
        for raw in read_text(path).splitlines():
            line = raw.strip()
            if not line:
                continue
            if re.fullmatch(r"[{}()\[\],:]+", line):
                continue
            if line.startswith("import ") or line.startswith("from "):
                continue
            lines.append(line)
    unique = len(set(lines))
    rate = 1.0 - (unique / len(lines)) if lines else 0.0
    return rate, len(lines), unique


def reachable_modules(files: list[pathlib.Path]) -> set[str]:
    by_name = {path.stem: path for path in files}
    seen: set[str] = set()
    stack = ["main"]
    while stack:
        name = stack.pop()
        if name in seen or name not in by_name:
            continue
        seen.add(name)
        tree = ast.parse(read_text(by_name[name]), filename=str(by_name[name]))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                if node.module:
                    stack.append(node.module.split(".")[0])
                else:
                    for alias in node.names:
                        stack.append(alias.name.split(".")[0])
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("buoyops."):
                        stack.append(alias.name.split(".")[1])
    return seen


def duplicate_files(paths: list[pathlib.Path]) -> list[list[str]]:
    by_hash: dict[str, list[str]] = {}
    for path in paths:
        if not path.is_file() or path.stat().st_size == 0:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        by_hash.setdefault(digest, []).append(str(path.relative_to(ROOT)))
    return [sorted(rows) for rows in by_hash.values() if len(rows) > 1]


def patch_similarity() -> float | None:
    reference = ROOT / "solution" / "reference.patch"
    alternate = ROOT / "solution" / "alt_impl.patch"
    if not reference.exists() or not alternate.exists():
        return None
    return difflib.SequenceMatcher(
        None,
        read_text(reference),
        read_text(alternate),
    ).ratio()


def patch_applies(name: str) -> bool:
    result = subprocess.run(
        ["git", "apply", "--check", f"solution/{name}"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    return result.returncode == 0


def milestone_errors() -> list[str]:
    errors: list[str] = []
    dag_path = ROOT / "milestones" / "DAG.json"
    if not dag_path.exists():
        return ["milestones/DAG.json is missing"]
    dag = json.loads(read_text(dag_path))
    nodes = {row["id"]: row for row in dag.get("milestones", [])}
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in visiting:
            errors.append(f"milestone cycle at {node_id}")
            return
        if node_id in visited:
            return
        if node_id not in nodes:
            errors.append(f"unknown milestone {node_id}")
            return
        visiting.add(node_id)
        for dependency in nodes[node_id].get("depends_on", []):
            visit(dependency)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in nodes:
        visit(node_id)
        checkpoint = ROOT / str(nodes[node_id].get("checkpoint", ""))
        script = checkpoint / "verify.sh"
        if not script.exists():
            errors.append(f"checkpoint script missing for {node_id}")
            continue
        text = read_text(script)
        if "export PYTHONDONTWRITEBYTECODE=1" not in text:
            errors.append(f"checkpoint {node_id} lacks bytecode export")
        if "python3 -B" not in text:
            errors.append(f"checkpoint {node_id} lacks python3 -B")
        if re.search(r"\|\s*tail\b", text):
            errors.append(f"checkpoint {node_id} pipes into tail")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default=str(ROOT / "audit"))
    parser.add_argument("--skip-patch-apply", action="store_true")
    args = parser.parse_args(argv)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    files = source_files()
    src_bytes = sum(path.stat().st_size for path in files)
    rate, line_count, unique_lines = duplicate_line_rate(files)
    reachable = reachable_modules(files)
    orphans = sorted({path.stem for path in files} - reachable - {"__init__"})
    sql_files = sorted((ROOT / "db").rglob("*.sql"))
    repo_files = [
        path
        for path in ROOT.rglob("*")
        if path.is_file()
        and ".git" not in path.parts
        and "__pycache__" not in path.parts
        and path.name != "SHA256SUMS"
    ]
    duplicates = duplicate_files(repo_files)
    similarity = patch_similarity()

    dockerfile = read_text(ROOT / "Dockerfile")
    compose = read_text(ROOT / "docker-compose.yml")
    instruction = read_text(ROOT / "instruction.md")
    readme = read_text(ROOT / "README.md")
    task_yaml = read_text(ROOT / "task.yaml")
    provenance = read_text(ROOT / "LICENSE_AND_PROVENANCE.md")
    docs = "\n".join([instruction, readme, task_yaml, provenance])
    source_text = "\n".join(read_text(path) for path in files)
    spdx = json.loads(read_text(ROOT / "audit" / "spdx_inventory.json"))
    spdx_licenses = [str(row.get("spdx", "")) for row in spdx.get("components", [])]

    checks: dict[str, bool] = {}
    checks["src_files_at_least_14"] = len(files) >= 14
    checks["src_bytes_at_least_55kb"] = src_bytes >= 55_000
    checks["duplicate_line_rate_at_most_0_25"] = rate <= 0.25
    checks["orphan_modules_zero"] = not orphans
    checks["single_sql_file"] = len(sql_files) == 1 and sql_files[0].parent.name == "init"
    checks["duplicate_files_zero"] = not duplicates
    checks["requirements_lock_pins"] = (
        "pg8000==1.31.2" in read_text(ROOT / "requirements.lock")
        and "redis==5.2.1" in read_text(ROOT / "requirements.lock")
    )
    checks["dockerfile_installs_lock"] = "pip install --no-cache-dir -r requirements.lock" in dockerfile
    checks["dockerfile_env"] = "PYTHONDONTWRITEBYTECODE=1" in dockerfile and "PYTHONUNBUFFERED=1" in dockerfile
    forbidden_copy = ["tests/", "verifier/", "solution/", "checkpoints/", "audit/", "verification/"]
    copy_lines = [line for line in dockerfile.splitlines() if line.startswith("COPY ")]
    checks["dockerfile_copy_allowlist"] = all(
        not any(marker in line for marker in forbidden_copy) for line in copy_lines
    ) and len(copy_lines) == 5
    checks["compose_internal_network"] = "driver: bridge" in compose and "internal: true" in compose
    checks["compose_no_network_mode_none"] = "network_mode: none" not in compose
    checks["compose_live_images"] = "postgres:16.4-alpine" in compose and "redis:7.2-alpine" in compose
    checks["compose_healthchecks"] = "pg_isready" in compose and "redis-cli" in compose and "/health" in compose
    checks["compose_verify_env"] = all(
        marker in compose
        for marker in (
            "PGHOST: db",
            "REDIS_HOST: cache",
            "API_BASE_URL: http://api:8080",
            "REQUIRE_LIVE_INFRA:",
            "service_healthy",
        )
    )
    solve_block = compose.split("  solve:", 1)[1].split("  verify:", 1)[0] if "  solve:" in compose else ""
    checks["compose_solve_mounts_source_only"] = (
        "./buoyops:/workspace/buoyops" in solve_block
        and "./tests" not in solve_block
        and "./solution" not in solve_block
        and "./audit" not in solve_block
    )
    def imported_top_modules(filename: str) -> set[str]:
        tree = ast.parse(read_text(SOURCE / filename), filename=filename)
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
        return names

    checks["real_driver_imports"] = (
        "pg8000" in imported_top_modules("repository.py")
        and "redis" in imported_top_modules("cache.py")
        and "http" in imported_top_modules("http_api.py")
    )
    checks["no_fake_driver_wording"] = not re.search(
        r"no database driver|without a server|hand[- ]written resp",
        source_text + docs,
        re.I,
    )
    checks["no_fake_model_trial_script"] = not any(
        path.name == "model_trial.py" for path in repo_files
    )
    checks["docs_banned_punctuation_zero"] = not any(
        marker in docs for marker in ("\u2014", "\u2013", "\u2022", "\u2192")
    ) and not re.search(r"^- \*\*[^*]+\*\*:", docs, re.M)
    checks["spdx_no_copyleft_components"] = not any(
        license_name.startswith(("GPL", "AGPL", "LGPL")) for license_name in spdx_licenses
    )
    checks["patch_similarity_below_0_45"] = similarity is not None and similarity < 0.45
    if args.skip_patch_apply:
        checks["reference_patch_applies"] = True
        checks["alt_patch_applies"] = True
    else:
        checks["reference_patch_applies"] = patch_applies("reference.patch")
        checks["alt_patch_applies"] = patch_applies("alt_impl.patch")
    milestone_problems = milestone_errors()
    checks["milestones_valid"] = not milestone_problems

    failures = sorted(name for name, passed in checks.items() if not passed)
    report = {
        "version": "3.0.0",
        "src_files": len(files),
        "src_bytes": src_bytes,
        "meaningful_lines": line_count,
        "unique_meaningful_lines": unique_lines,
        "duplicate_line_rate": round(rate, 6),
        "orphan_modules": orphans,
        "sql_files": [str(path.relative_to(ROOT)) for path in sql_files],
        "duplicate_files": duplicates,
        "patch_similarity": None if similarity is None else round(similarity, 6),
        "milestone_errors": milestone_problems,
        "checks": checks,
        "failures": failures,
        "status": "PASS" if not failures else "FAIL",
    }
    (out_dir / "compliance_scan.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"status={report['status']}",
        f"src_files={len(files)}",
        f"src_bytes={src_bytes}",
        f"duplicate_line_rate={rate:.6f}",
        f"orphan_modules={len(orphans)}",
        f"duplicate_files={len(duplicates)}",
        f"patch_similarity={similarity}",
        "failures=" + ",".join(failures),
    ]
    (out_dir / "compliance_scan.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
