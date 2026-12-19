"""Compatibility wrapper delegating to demo/produce_video.py --mode mock --draft."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from demo.produce_video import main as produce_main


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.extend(["--mode", "mock", "--draft"])
    raise SystemExit(produce_main())
