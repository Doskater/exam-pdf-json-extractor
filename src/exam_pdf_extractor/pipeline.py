"""End-to-end PDF extraction pipeline."""

from __future__ import annotations

from dataclasses import asdict
import csv
import json
from pathlib import Path
from typing import Any

import fitz

from .assets import associate_assets, extract_visual_assets
from .ocr import ocr_page, tesseract_available
from .parsing import PageRecord, TextLine, extract_questions
from .text_utils import clean_inline, clean_text


def run_profile(input_dir: Path, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    profiles = []
    for pdf_path in _pdf_files(input_dir):
        with fitz.open(pdf_path) as doc:
            page_profiles = []
            for page_index, page in enumerate(doc, start=1):
                text = clean_text(page.get_text("text", sort=True) or "")
                page_profiles.append(
                    {
                        "page": page_index,
                        "rotation": page.rotation,
                        "width": round(page.rect.width, 2),
                        "height": round(page.rect.height, 2),
                        "text_chars": len(text),
                        "image_count": len(page.get_images(full=True)),
                        "drawing_count": len(page.get_drawings()),
                    }
                )
            profiles.append(
                {
                    "source_file": pdf_path.name,
                    "page_count": doc.page_count,
                    "pages": page_profiles,
                }
            )

    profile = {"input_dir": str(input_dir), "pdf_count": len(profiles), "documents": profiles}
    _write_json(output_dir / "dataset_profile.json", profile)
    _write_profile_csv(output_dir / "dataset_profile.csv", profiles)
    print(f"profile: inspected {len(profiles)} PDFs | wrote {output_dir / 'dataset_profile.json'}")
    return profile


def run_extraction(
    input_dir: Path,
    output_dir: Path,
    ocr_mode: str = "auto",
    render_scale: float = 2.0,
    max_assets_per_page: int = 3,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_dir = output_dir / "json"
    assets_dir = output_dir / "assets"
    json_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    documents = []
    for pdf_path in _pdf_files(input_dir):
        document = extract_pdf(
            pdf_path=pdf_path,
            output_dir=output_dir,
            ocr_mode=ocr_mode,
            render_scale=render_scale,
            max_assets_per_page=max_assets_per_page,
        )
        documents.append(document)
        _write_json(json_dir / f"{pdf_path.stem}.json", document)

    combined = {
        "schema_version": "1.0",
        "input_dir": str(input_dir),
        "pdf_count": len(documents),
        "documents": documents,
        "summary": _summarize_documents(documents),
    }
    _write_json(output_dir / "exams.json", combined)
    _write_quality_report(output_dir / "quality_report.md", combined)
    _write_profile_csv(output_dir / "dataset_profile.csv", [doc["profile"] for doc in documents])
    print(
        "extract: processed "
        f"{len(documents)} PDFs | questions={combined['summary']['questions']} "
        f"assets={combined['summary']['assets']} | wrote {output_dir / 'exams.json'}"
    )
    return combined


def extract_pdf(
    pdf_path: Path,
    output_dir: Path,
    ocr_mode: str,
    render_scale: float,
    max_assets_per_page: int,
) -> dict[str, Any]:
    with fitz.open(pdf_path) as doc:
        pages = [_page_record(page, index, ocr_mode) for index, page in enumerate(doc, start=1)]
        questions = extract_questions(pdf_path.stem, pages)
        assets = extract_visual_assets(
            doc=doc,
            source_stem=pdf_path.stem,
            assets_dir=output_dir / "assets" / pdf_path.stem,
            render_scale=render_scale,
            max_assets_per_page=max_assets_per_page,
        )
        associate_assets(questions, assets)

        profile = {
            "source_file": pdf_path.name,
            "page_count": doc.page_count,
            "embedded_text_pages": sum(1 for page in pages if page.text_source == "embedded" and page.text_chars > 0),
            "ocr_pages": sum(1 for page in pages if page.text_source == "ocr"),
            "empty_text_pages": sum(1 for page in pages if page.text_chars == 0),
            "rotated_pages": [page.page for page in pages if page.rotation],
            "image_pages": sum(1 for page in pages if page.image_count > 0),
            "drawing_pages": sum(1 for page in pages if page.drawing_count > 0),
            "questions": len(questions),
            "answers_found": sum(1 for question in questions if question["answer"]),
            "assets": len(assets),
            "warnings": _document_warnings(pdf_path.name, pages, questions),
        }

        return {
            "schema_version": "1.0",
            "source_file": pdf_path.name,
            "source_path": str(pdf_path),
            "profile": profile,
            "pages": [_page_summary(page) for page in pages],
            "questions": questions,
            "assets": assets,
        }


def _page_record(page: fitz.Page, page_number: int, ocr_mode: str) -> PageRecord:
    embedded_text = clean_text(page.get_text("text", sort=True) or "")
    text_source = "embedded"
    text = embedded_text

    should_ocr = ocr_mode == "always" or (ocr_mode == "auto" and len(embedded_text) < 40)
    if should_ocr:
        ocr_text = ocr_page(page)
        if ocr_text and (ocr_mode == "always" or len(ocr_text) > len(embedded_text)):
            text = ocr_text
            text_source = "ocr"

    lines = _embedded_lines(page, page_number)
    if text_source == "ocr":
        lines = _synthetic_ocr_lines(text, page_number, page.rect.width, page.rect.height)

    return PageRecord(
        page=page_number,
        width=page.rect.width,
        height=page.rect.height,
        rotation=page.rotation,
        text=text,
        text_source=text_source,
        text_chars=len(text),
        image_count=len(page.get_images(full=True)),
        drawing_count=len(page.get_drawings()),
        lines=lines,
    )


def _embedded_lines(page: fitz.Page, page_number: int) -> list[TextLine]:
    lines: list[TextLine] = []
    page_dict = page.get_text("dict")
    for block in page_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            text = clean_inline("".join(span.get("text", "") for span in line.get("spans", [])))
            if not text:
                continue
            bbox = tuple(float(value) for value in line["bbox"])
            lines.append(TextLine(text=text, page=page_number, bbox=bbox, source="embedded"))
    return lines


def _synthetic_ocr_lines(text: str, page_number: int, width: float, height: float) -> list[TextLine]:
    clean_lines = [line for line in clean_text(text).splitlines() if line.strip()]
    if not clean_lines:
        return []
    usable_height = max(1.0, height - 110)
    step = usable_height / max(len(clean_lines), 1)
    lines: list[TextLine] = []
    for index, line in enumerate(clean_lines):
        y0 = 55 + index * step
        y1 = min(y0 + max(10.0, step * 0.8), height - 55)
        lines.append(TextLine(text=line, page=page_number, bbox=(45.0, y0, width - 45.0, y1), source="ocr"))
    return lines


def _page_summary(page: PageRecord) -> dict[str, Any]:
    data = asdict(page)
    data.pop("lines", None)
    data["sample_text"] = clean_inline(page.text)[:240]
    data.pop("text", None)
    return data


def _summarize_documents(documents: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "pages": sum(doc["profile"]["page_count"] for doc in documents),
        "questions": sum(len(doc["questions"]) for doc in documents),
        "answers_found": sum(doc["profile"]["answers_found"] for doc in documents),
        "assets": sum(len(doc["assets"]) for doc in documents),
        "ocr_pages": sum(doc["profile"]["ocr_pages"] for doc in documents),
        "rotated_pages": sum(len(doc["profile"]["rotated_pages"]) for doc in documents),
        "documents_with_warnings": sum(1 for doc in documents if doc["profile"]["warnings"]),
    }


def _document_warnings(name: str, pages: list[PageRecord], questions: list[dict[str, Any]]) -> list[str]:
    warnings: list[str] = []
    if any(page.text_source == "ocr" for page in pages):
        warnings.append("OCR fallback used; sampled pages need human/VLM review for exact math and handwriting fidelity.")
    if any(page.rotation for page in pages):
        warnings.append("Rotated pages detected; PyMuPDF normalized extraction, but visual QA is recommended.")
    if "two_columns" in name or "arxiv" in name:
        warnings.append("Two-column prose source; parser preserves page text profile but question extraction is not expected.")
    if not questions:
        warnings.append("No question records detected by current heuristics.")
    low_conf = sum(1 for question in questions if question["confidence"] < 0.75)
    if low_conf:
        warnings.append(f"{low_conf} question records have confidence below 0.75.")
    return warnings


def _pdf_files(input_dir: Path) -> list[Path]:
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")
    return sorted(input_dir.glob("*.pdf"))


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_profile_csv(path: Path, profiles: list[dict[str, Any]]) -> None:
    rows = []
    for profile in profiles:
        rows.append(
            {
                "source_file": profile["source_file"],
                "page_count": profile["page_count"],
                "embedded_text_pages": profile.get("embedded_text_pages", ""),
                "ocr_pages": profile.get("ocr_pages", ""),
                "empty_text_pages": profile.get("empty_text_pages", ""),
                "rotated_pages": ",".join(str(page) for page in profile.get("rotated_pages", [])),
                "questions": profile.get("questions", ""),
                "answers_found": profile.get("answers_found", ""),
                "assets": profile.get("assets", ""),
            }
        )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "source_file",
                "page_count",
                "embedded_text_pages",
                "ocr_pages",
                "empty_text_pages",
                "rotated_pages",
                "questions",
                "answers_found",
                "assets",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def _write_quality_report(path: Path, combined: dict[str, Any]) -> None:
    lines = [
        "# Extraction Quality Report",
        "",
        "## Summary",
        "",
        f"- PDFs processed: {combined['pdf_count']}",
        f"- Pages processed: {combined['summary']['pages']}",
        f"- Question records: {combined['summary']['questions']}",
        f"- Answer-key matches: {combined['summary']['answers_found']}",
        f"- Cropped visual assets: {combined['summary']['assets']}",
        f"- OCR pages: {combined['summary']['ocr_pages']}",
        f"- Rotated pages: {combined['summary']['rotated_pages']}",
        "",
        "## Documents",
        "",
    ]

    for doc in combined["documents"]:
        profile = doc["profile"]
        lines.extend(
            [
                f"### {profile['source_file']}",
                "",
                f"- Pages: {profile['page_count']}",
                f"- Embedded text pages: {profile['embedded_text_pages']}",
                f"- OCR pages: {profile['ocr_pages']}",
                f"- Rotated pages: {profile['rotated_pages'] or 'none'}",
                f"- Questions: {profile['questions']}",
                f"- Answers found: {profile['answers_found']}",
                f"- Assets: {profile['assets']}",
            ]
        )
        if profile["warnings"]:
            lines.append("- Warnings:")
            for warning in profile["warnings"]:
                lines.append(f"  - {warning}")
        lines.append("")

    lines.extend(
        [
            "## Notes For Production Use",
            "",
            "- Confidence below 0.75 is intentionally exposed instead of hidden.",
            "- Scanned pages should use OCR plus layout-aware review or a VLM pass for diagrams and handwriting.",
            "- Cropped visual assets are associated by page/region proximity and should be spot-checked before bulk ingestion.",
            "- The schema keeps provenance fields so rejected or low-confidence records can be routed to manual QA.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
