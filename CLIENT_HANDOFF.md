# Client Handoff

## What This Pipeline Does

The pipeline converts a directory of educational PDFs into structured JSON plus cropped visual assets. It is designed for exam papers with mixed text, multiple-choice options, diagrams, tables, scanned pages, answer keys, and multi-page questions.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Install Tesseract if scanned PDFs need OCR:

```bash
brew install tesseract
```

## First Run

```bash
python3 exam_pdf_extract.py extract \
  --input-dir /path/to/pdf_folder \
  --output-dir sample_output \
  --ocr auto \
  --max-assets-per-page 3
```

Review these files:

- `sample_output/exams.json`
- `sample_output/json/*.json`
- `sample_output/assets/*/*.png`
- `sample_output/dataset_profile.csv`
- `sample_output/quality_report.md`

## JSON Contract

The schema is documented in:

```text
docs/exam_json_schema.json
```

Each question record keeps:

- stable `id`
- question `number` and `section`
- `page_span`
- prompt text
- multiple-choice `options`
- optional answer-key match
- associated cropped asset IDs
- confidence score
- extraction notes for QA

## Known Limitations

- OCR is page-level in this demo. A production version should add layout-aware OCR or a VLM pass for scanned math and handwritten answer areas.
- Visual asset association uses page and region proximity. It is scalable, but a validation pass should spot-check asset/question pairing before bulk ingestion.
- Some PDFs do not contain answer keys. The pipeline leaves `answer` as `null` instead of guessing.
- Highly decorative vector pages can create extra candidate crops. The `--max-assets-per-page` setting controls output volume.

## Recommended Production Additions

- Add client-provided JSON schema validation to CI.
- Add a review queue for records with `confidence < 0.75`.
- Add a VLM extraction stage for pages with `text_source = "ocr"` or dense diagrams.
- Store the output in object storage plus a database table keyed by `source_file`, `page`, and `question_id`.
- Add per-client parser profiles when exam publishers use stable templates.
