# Response To Brief

## Brief Requirement Coverage

| Requirement | Implementation |
| --- | --- |
| Extract text, options, and answers | PyMuPDF text extraction, option parser, ACT scoring-key extraction, PISA rubric answer extraction |
| Structured JSON schema | `docs/exam_json_schema.json`, per-PDF JSON, combined `exams.json` |
| Image/diagram cropping | PNG crops for embedded images and vector drawing clusters |
| Link images to questions | Page/region proximity association with asset IDs on question records |
| Complex layouts | Handles embedded text, two-column pages, rotated pages, scanned pages, and multi-page continuations |
| OCR/VLM readiness | Tesseract OCR fallback plus explicit confidence/warning routing for VLM or manual review |
| Scalable script | Batch CLI processes every PDF in an input directory |

## Validation Dataset

The demo was run on 8 real PDFs covering:

- SAT-style two-column multiple-choice pages
- ACT practice test pages and scoring keys
- Cambridge IGCSE math and physics papers
- scanned exam pages requiring OCR fallback
- rotated pages
- arXiv two-column prose as a layout stress test
- PISA released items with tables/charts and rubrics

## Delivery Artifacts

- `exam_pdf_extract.py`
- `src/exam_pdf_extractor/`
- `docs/exam_json_schema.json`
- `tests/`
- `sample_output/quality_report.md`
- full `sample_output/exams.json`, per-PDF JSON, and cropped PNG assets generated locally by the CLI

## Engineering Notes

The pipeline does not claim fake certainty. Records keep confidence and extraction notes, so the client can route only risky pages to human QA or a VLM pass. This is the right production pattern for a large PDF library because scanned math, dense diagrams, and publisher-specific layout quirks will need measurable validation.
