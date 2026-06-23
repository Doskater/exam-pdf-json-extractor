#!/usr/bin/env python3
"""Command-line entrypoint for the exam PDF extraction demo."""

from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from exam_pdf_extractor.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
