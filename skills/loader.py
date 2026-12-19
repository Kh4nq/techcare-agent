import re
from pathlib import Path

from common.contracts import ErrorCode
from common.errors import TechCareError


_SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _read_skill(name: str, root: Path) -> tuple[str, list[str]]:
    try:
        path = (root / name / "SKILL.md").resolve()
        try:
            path.relative_to(root)
        except ValueError:
            raise TechCareError(ErrorCode.FORBIDDEN, "Đường dẫn kỹ năng nằm ngoài thư mục cho phép.") from None
        if not path.is_file():
            raise TechCareError(ErrorCode.NOT_FOUND, "Không tìm thấy SKILL.md.")
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        raise TechCareError(ErrorCode.NOT_FOUND, "Không tìm thấy SKILL.md.") from None
    except UnicodeDecodeError:
        raise TechCareError(ErrorCode.INVALID_INPUT, "SKILL.md phải dùng UTF-8.") from None
    except (OSError, RuntimeError):
        raise TechCareError(ErrorCode.INTERNAL, "Không thể đọc SKILL.md.") from None

    if not lines or lines[0] != "---":
        raise TechCareError(ErrorCode.INVALID_INPUT, "Thiếu dòng mở front matter.")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise TechCareError(ErrorCode.INVALID_INPUT, "Thiếu dòng đóng front matter.") from None

    metadata = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        key = key.strip()
        if not separator or not key:
            continue
        if key in metadata:
            raise TechCareError(ErrorCode.INVALID_INPUT, "Khóa front matter bị trùng.")
        metadata[key] = value.strip()

    description = metadata.get("description", "")
    if metadata.get("name") != name or not description:
        raise TechCareError(ErrorCode.INVALID_INPUT, "Tên hoặc mô tả kỹ năng không hợp lệ.")
    return description, lines[end + 1 :]


def catalog(skills_dir: Path) -> dict[str, str]:
    try:
        root = skills_dir.resolve()
        entries = sorted(root.iterdir())
        descriptions = {}
        for entry in entries:
            if _SKILL_NAME.fullmatch(entry.name) and entry.is_dir() and (entry / "SKILL.md").is_file():
                descriptions[entry.name], _ = _read_skill(entry.name, root)
        return descriptions
    except (FileNotFoundError, NotADirectoryError):
        raise TechCareError(ErrorCode.NOT_FOUND, "Không tìm thấy thư mục kỹ năng.") from None
    except (OSError, RuntimeError):
        raise TechCareError(ErrorCode.INTERNAL, "Không thể duyệt thư mục kỹ năng.") from None


def load_skill(name: str, skills_dir: Path) -> str:
    if not _SKILL_NAME.fullmatch(name):
        raise TechCareError(ErrorCode.INVALID_INPUT, "Tên kỹ năng không hợp lệ.")
    try:
        root = skills_dir.resolve()
    except (OSError, RuntimeError):
        raise TechCareError(ErrorCode.INTERNAL, "Không thể xác định thư mục kỹ năng.") from None
    _, body_lines = _read_skill(name, root)
    body = "\n".join(body_lines).strip()
    if not body:
        raise TechCareError(ErrorCode.INVALID_INPUT, "Nội dung kỹ năng bị rỗng.")
    return body
