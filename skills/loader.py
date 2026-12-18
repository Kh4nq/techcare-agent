from pathlib import Path
from common.errors import FeatureNotImplemented


def catalog(skills_dir: Path) -> dict[str, str]:
    raise FeatureNotImplemented("TODO-M03-SKILL-CATALOG")


def load_skill(name: str, skills_dir: Path) -> str:
    raise FeatureNotImplemented("TODO-M03-SKILL-LOAD")
