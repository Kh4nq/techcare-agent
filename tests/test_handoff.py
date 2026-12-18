"""Verify handoff files/ownership/encoding, without claiming feature completion."""
import re
import subprocess
from pathlib import Path
from common.config import ROOT


def task_owned_paths(task: Path) -> set[str]:
    text = task.read_text(encoding="utf-8")
    owned = text.split("## 3. Files sở hữu", 1)[1].split("## 4.", 1)[0]
    return set(re.findall(r"^- `([^`]+)`", owned, flags=re.MULTILINE))


def test_task_packages_match_existing_files_without_conflicting_owners():
    tasks = sorted((ROOT / "docs/tasks").glob("M0*.md"))
    assert len(tasks) == 4
    seen = {}
    for task in tasks:
        content = task.read_text(encoding="utf-8")
        assert "## 15. Progress" in content
        assert "## 13. Prompt" in content
        for path in task_owned_paths(task):
            assert (ROOT / path).is_file(), f"Missing owned file: {path}"
            assert path not in seen, f"Ownership conflict: {path}"
            seen[path] = task.name


def test_every_feature_source_has_an_owner():
    owned = set().union(*(task_owned_paths(p) for p in (ROOT / "docs/tasks").glob("M0*.md")))
    for folder in ["common", "agent", "tools", "memory", "rag", "skills", "workflow", "security", "eval", "data"]:
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                relative = path.relative_to(ROOT).as_posix()
                # Private helpers inherit their module owner. eval/ has two owners.
                if relative not in owned:
                    assert folder != "eval" and any(name.startswith(folder + "/") for name in owned), relative


def test_mandatory_and_advanced_requirements_have_owners():
    content = (ROOT / "docs/REQUIREMENTS.md").read_text(encoding="utf-8")
    for feature in [f"F{i:02}" for i in range(1, 9)] + ["A09", "A10"]:
        row = next(line for line in content.splitlines() if line.startswith(f"| {feature} |"))
        assert re.search(r"M0[1-4]", row)


def test_ignore_blocks_credentials_references_and_raw_runs():
    # A source-copy simulation intentionally has no Git metadata.
    if not (ROOT / ".git").exists():
        return
    for path in [".env", ".env.local", "subdir/.env", ".venv/x", ".references/assignmet.pdf",
                 "references/demo.py", "id_rsa", "secret.key", "state.sqlite", "runs/mock/raw.jsonl",
                 "cache.db-wal", "venv/pyvenv.cfg", ".ruff_cache/data", "audit.jsonl", "trace.log"]:
        assert subprocess.run(["git", "check-ignore", "--no-index", "--quiet", path], cwd=ROOT).returncode == 0, path
    for path in [".env.example", "data/orders.json", "requirements.lock.txt", "runs/README.md"]:
        assert subprocess.run(["git", "check-ignore", "--no-index", "--quiet", path], cwd=ROOT).returncode == 1, path


def test_vietnamese_documents_and_policy_data_are_not_corrupted():
    paths = list((ROOT / "docs").rglob("*.md")) + list((ROOT / "data/policies").glob("*.md"))
    paths += [ROOT / name for name in ["README.md", "AGENTS.md", "STATUS.md"]]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert "\ufffd" not in text and "??" not in text, path
        assert any("\u00c0" <= c <= "\u1ef9" for c in text), path
    assert "Bàn phím cơ" in (ROOT / "data/inventory.json").read_text(encoding="utf-8")
    assert "Chính sách đổi trả" in (ROOT / "data/policies/return_policy.md").read_text(encoding="utf-8")


def test_reference_materials_are_not_copied_into_project():
    assert not (ROOT / ".references").exists()
    assert not (ROOT / "references").exists()
    assert not list(ROOT.glob("*.pdf"))
