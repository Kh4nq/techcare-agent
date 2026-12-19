import sys
from pathlib import Path

import pytest

from common.contracts import ErrorCode
from common.errors import TechCareError
from skills.loader import catalog, load_skill


SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills"
FRONT_MATTER = "---\nname: sample-skill\ndescription: Sample description\n---\n"


def _write_skill(root: Path, content: str, name: str = "sample-skill") -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    path = directory / "SKILL.md"
    path.write_bytes(content.encode("utf-8"))
    return path


def test_catalog_lists_only_real_skill_metadata() -> None:
    descriptions = catalog(SKILLS_DIR)
    assert set(descriptions) == {"process-return"}
    description = descriptions["process-return"]
    assert description.strip()
    assert "# Quy trình xử lý đổi trả" not in description


def test_load_real_skill_returns_only_body() -> None:
    body = load_skill("process-return", SKILLS_DIR)
    assert body.startswith("# Quy trình xử lý đổi trả")
    assert "---" not in body.splitlines()


def test_unknown_front_matter_keys_are_ignored(tmp_path: Path) -> None:
    content = FRONT_MATTER.replace("\n---\n", "\nallowed-tools: lookup_order\nhooks: sample\n---\n")
    _write_skill(tmp_path, content + "\n Sample body \n")
    assert catalog(tmp_path) == {"sample-skill": "Sample description"}
    assert load_skill("sample-skill", tmp_path) == "Sample body"


def test_crlf_is_accepted(tmp_path: Path) -> None:
    _write_skill(tmp_path, (FRONT_MATTER + "\n# Title\n\nDetails\n").replace("\n", "\r\n"))
    assert catalog(tmp_path) == {"sample-skill": "Sample description"}
    assert load_skill("sample-skill", tmp_path) == "# Title\n\nDetails"


def test_catalog_ignores_entries_outside_allowlist(tmp_path: Path) -> None:
    _write_skill(tmp_path, FRONT_MATTER)
    _write_skill(tmp_path, "Malformed", "Uppercase")
    _write_skill(tmp_path / "container", "Malformed")
    (tmp_path / "missing-file").mkdir()
    assert catalog(tmp_path) == {"sample-skill": "Sample description"}


@pytest.mark.parametrize("name", ["../sample-skill", "nested/sample-skill", "Sample-skill"])
def test_invalid_skill_name(tmp_path: Path, name: str) -> None:
    with pytest.raises(TechCareError) as error:
        load_skill(name, tmp_path)
    assert error.value.code == ErrorCode.INVALID_INPUT


def test_missing_skill_or_skill_file(tmp_path: Path) -> None:
    (tmp_path / "missing-file").mkdir()
    for name in ("missing-skill", "missing-file"):
        with pytest.raises(TechCareError) as error:
            load_skill(name, tmp_path)
        assert error.value.code == ErrorCode.NOT_FOUND


def test_missing_skills_root(tmp_path: Path) -> None:
    with pytest.raises(TechCareError) as error:
        catalog(tmp_path / "missing")
    assert error.value.code == ErrorCode.NOT_FOUND


@pytest.mark.parametrize("link_directory", [True, False], ids=["directory", "file"])
def test_symlink_outside_skills_root_is_forbidden(tmp_path: Path, link_directory: bool) -> None:
    root = tmp_path / "skills"
    root.mkdir()
    outside = _write_skill(tmp_path / "outside", FRONT_MATTER + "Outside body")
    link = root / "sample-skill"
    target = outside.parent
    if not link_directory:
        link.mkdir()
        link /= "SKILL.md"
        target = outside
    try:
        link.symlink_to(target, target_is_directory=link_directory)
    except NotImplementedError:
        pytest.skip("Symlink creation is unsupported on this platform.")
    except OSError as error:
        if sys.platform != "win32":
            raise
        pytest.skip(f"Windows could not create a symlink: {error.strerror}")

    with pytest.raises(TechCareError) as error:
        load_skill("sample-skill", root)
    assert error.value.code == ErrorCode.FORBIDDEN
    with pytest.raises(TechCareError) as error:
        catalog(root)
    assert error.value.code == ErrorCode.FORBIDDEN


@pytest.mark.parametrize(
    "front_matter",
    [
        FRONT_MATTER.removeprefix("---\n"),
        FRONT_MATTER.removesuffix("---\n"),
        FRONT_MATTER.replace("\n---\n", "\nname: sample-skill\n---\n"),
        FRONT_MATTER.replace("\n---\n", "\nhooks: one\nhooks: two\n---\n"),
        FRONT_MATTER.replace("name: sample-skill", "name: other-skill"),
        FRONT_MATTER.replace("Sample description", "  "),
    ],
    ids=[
        "missing-opening", "missing-closing", "duplicate-name", "duplicate-unknown",
        "name-mismatch", "empty-description",
    ],
)
def test_invalid_front_matter(tmp_path: Path, front_matter: str) -> None:
    _write_skill(tmp_path, front_matter + "Sample body")
    with pytest.raises(TechCareError) as error:
        catalog(tmp_path)
    assert error.value.code == ErrorCode.INVALID_INPUT
    with pytest.raises(TechCareError) as error:
        load_skill("sample-skill", tmp_path)
    assert error.value.code == ErrorCode.INVALID_INPUT


def test_empty_body_is_invalid_when_loading(tmp_path: Path) -> None:
    _write_skill(tmp_path, FRONT_MATTER + "\n  \t\n")
    assert catalog(tmp_path) == {"sample-skill": "Sample description"}
    with pytest.raises(TechCareError) as error:
        load_skill("sample-skill", tmp_path)
    assert error.value.code == ErrorCode.INVALID_INPUT
