"""CLI for the exam PDF extraction pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import run_extraction, run_profile


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract exam PDFs into structured JSON plus cropped visual assets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    profile = subparsers.add_parser("profile", help="Inspect source PDFs without writing full question JSON.")
    profile.add_argument("--input-dir", required=True, type=Path, help="Directory containing PDF files.")
    profile.add_argument("--output-dir", default=Path("sample_output"), type=Path, help="Output directory.")

    extract = subparsers.add_parser("extract", help="Run the full extraction pipeline.")
    extract.add_argument("--input-dir", required=True, type=Path, help="Directory containing PDF files.")
    extract.add_argument("--output-dir", default=Path("sample_output"), type=Path, help="Output directory.")
    extract.add_argument(
        "--ocr",
        choices=["auto", "always", "never"],
        default="auto",
        help="OCR mode. auto OCRs pages with little or no embedded text.",
    )
    extract.add_argument(
        "--render-scale",
        default=2.0,
        type=float,
        help="Scale factor used when rendering cropped PNG assets.",
    )
    extract.add_argument(
        "--max-assets-per-page",
        default=3,
        type=int,
        help="Maximum visual crops to save for a single page.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "profile":
        run_profile(args.input_dir, args.output_dir)
        return 0

    if args.command == "extract":
        run_extraction(
            input_dir=args.input_dir,
            output_dir=args.output_dir,
            ocr_mode=args.ocr,
            render_scale=args.render_scale,
            max_assets_per_page=args.max_assets_per_page,
        )
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2
