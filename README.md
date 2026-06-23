# Exam PDF to Structured JSON Extractor

A production-style Python demo for parsing real educational PDFs into structured JSON. It handles embedded text, OCR fallback for scanned pages, answer-key extraction, rotated pages, two-column layouts, and PNG crops for diagrams, tables, and image-based question assets.

The project was built against the real sample files in:

```bash
/Users/admin/Downloads/sample_pdfs
```

The source PDFs are not copied into the repo. For public portfolio safety, the repository keeps only aggregate sample reports from `sample_output/`; the full extracted JSON and cropped assets are generated locally by running the CLI against the real PDFs.

## Business Problem

An education publisher has many exam PDFs and needs a scalable way to turn them into production-ready JSON: question prompts, multiple-choice options, answer keys, page provenance, and linked visual assets. The difficult cases are mixed layouts, math formulas, tables, diagrams, rotated pages, scanned pages, and questions that can continue across page boundaries.

## Solution

The CLI reads a folder of PDFs and writes:

- one structured JSON file per PDF
- a combined `exams.json`
- cropped PNG visual assets under `assets/`
- `dataset_profile.csv` for quick review
- `quality_report.md` with confidence and warning notes

The parser exposes confidence instead of hiding uncertain records. That makes it suitable for a real production workflow where low-confidence pages are routed to OCR/VLM review or manual QA.

## Features

- Extracts embedded text and page-level metadata with PyMuPDF.
- Uses Tesseract OCR only when pages have little or no embedded text.
- Detects multiple-choice options such as `A)`, `A.`, `F.`, `G.`, `H.`, `J.`.
- Extracts ACT-style scoring-key answers and attaches them to question records.
- Extracts PISA item IDs and rubric/answer snippets.
- Crops embedded images and vector drawing clusters to PNG.
- Associates visual crops to nearby questions by page and layout region.
- Flags scanned, rotated, low-confidence, and two-column documents.
- Uses a documented JSON Schema in `docs/exam_json_schema.json`.

## Project Structure

```text
exam-pdf-json-extractor/
├── exam_pdf_extract.py
├── src/exam_pdf_extractor/
├── tests/
├── docs/exam_json_schema.json
├── sample_output/
├── CLIENT_HANDOFF.md
├── RESPONSE_TO_BRIEF.md
├── UPWORK_PROPOSAL.md
└── README.md
```

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Tesseract is optional but recommended for scanned PDFs. On this machine it is available at `/opt/homebrew/bin/tesseract`.

## Run The Demo

```bash
python3 exam_pdf_extract.py extract \
  --input-dir /Users/admin/Downloads/sample_pdfs \
  --output-dir sample_output \
  --ocr auto \
  --max-assets-per-page 3
```

The committed sample output intentionally excludes the full `exams.json`, per-PDF JSON files, and PNG crops because those artifacts can contain third-party exam text or images. The CLI regenerates them locally for validation or client review.

Profile only:

```bash
python3 exam_pdf_extract.py profile \
  --input-dir /Users/admin/Downloads/sample_pdfs \
  --output-dir sample_output
```

## Output JSON Shape

Each PDF JSON includes:

- `profile`: document counts, warnings, OCR pages, rotated pages
- `pages`: page metadata and short text samples
- `questions`: structured question records
- `assets`: cropped diagram/image/table records

Example question shape:

```json
{
  "id": "02-act-science-science-q1",
  "number": "1",
  "section": "Science",
  "page_span": [47],
  "prompt": "Based on Table 2, which of the following ratios best represents...",
  "options": [
    { "label": "A", "text": "1:2" },
    { "label": "B", "text": "1:8" }
  ],
  "answer": {
    "value": "A",
    "source": "answer_key",
    "page": 76,
    "confidence": 0.86
  },
  "assets": ["02-act-science-p046-a01"],
  "confidence": 0.92
}
```

## Tests

```bash
python3 -m unittest discover -s tests
python3 -m compileall exam_pdf_extract.py src tests
```

## Portfolio Use Case

This project demonstrates the exact skills the Upwork brief asks for: Python PDF extraction, structured JSON mapping, diagram/table cropping, OCR fallback, edge-case reporting, and scalable batch processing. The output is intentionally audit-friendly so a client can validate and extend it before running a full library of PDFs.
