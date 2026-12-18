"""Minimal CLI, with working scaffold validation and honest feature placeholders."""
import argparse
import json
from common.config import ROOT, Settings
from common.errors import FeatureNotImplemented
from tools.fixtures import validate_fixtures


def main() -> int:
    parser = argparse.ArgumentParser(description="TechCare Agent: Phase 0 scaffold")
    parser.add_argument("command", choices=["check", "chat", "staff"], nargs="?", default="check")
    args = parser.parse_args()
    settings = Settings()
    if args.command == "check":
        print(json.dumps({"phase": "scaffold", "mode": settings.mode,
                          "fixtures": validate_fixtures(ROOT), "provider_calls": 0}, ensure_ascii=False))
        return 0
    print(f"TODO-M01-CLI/{args.command}: chưa triển khai; không có thao tác nghiệp vụ")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
