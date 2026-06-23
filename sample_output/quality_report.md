# Extraction Quality Report

## Summary

- PDFs processed: 8
- Pages processed: 305
- Question records: 490
- Answer-key matches: 191
- Cropped visual assets: 305
- OCR pages: 10
- Rotated pages: 4

## Documents

### 01_sat_standard.pdf

- Pages: 56
- Embedded text pages: 55
- OCR pages: 0
- Rotated pages: none
- Questions: 131
- Answers found: 0
- Assets: 87
- Warnings:
  - 27 question records have confidence below 0.75.

### 02_act_science.pdf

- Pages: 82
- Embedded text pages: 81
- OCR pages: 0
- Rotated pages: none
- Questions: 181
- Answers found: 181
- Assets: 39
- Warnings:
  - 10 question records have confidence below 0.75.

### 03_igcse_math.pdf

- Pages: 16
- Embedded text pages: 16
- OCR pages: 0
- Rotated pages: none
- Questions: 20
- Answers found: 0
- Assets: 11
- Warnings:
  - 20 question records have confidence below 0.75.

### 04_scanned_exam.pdf

- Pages: 11
- Embedded text pages: 1
- OCR pages: 10
- Rotated pages: none
- Questions: 12
- Answers found: 0
- Assets: 12
- Warnings:
  - OCR fallback used; sampled pages need human/VLM review for exact math and handwriting fidelity.
  - 12 question records have confidence below 0.75.

### 05_rotated_exam.pdf

- Pages: 56
- Embedded text pages: 55
- OCR pages: 0
- Rotated pages: [2, 5, 8, 11]
- Questions: 126
- Answers found: 0
- Assets: 87
- Warnings:
  - Rotated pages detected; PyMuPDF normalized extraction, but visual QA is recommended.
  - 27 question records have confidence below 0.75.

### 06_arxiv_two_columns.pdf

- Pages: 15
- Embedded text pages: 15
- OCR pages: 0
- Rotated pages: none
- Questions: 0
- Answers found: 0
- Assets: 6
- Warnings:
  - Two-column prose source; parser preserves page text profile but question extraction is not expected.
  - No question records detected by current heuristics.

### 07_pisa_tables_charts.pdf

- Pages: 53
- Embedded text pages: 53
- OCR pages: 0
- Rotated pages: none
- Questions: 10
- Answers found: 10
- Assets: 53

### 08_multi_page_exam.pdf

- Pages: 16
- Embedded text pages: 16
- OCR pages: 0
- Rotated pages: none
- Questions: 10
- Answers found: 0
- Assets: 10
- Warnings:
  - 10 question records have confidence below 0.75.

## Notes For Production Use

- Confidence below 0.75 is intentionally exposed instead of hidden.
- Scanned pages should use OCR plus layout-aware review or a VLM pass for diagrams and handwriting.
- Cropped visual assets are associated by page/region proximity and should be spot-checked before bulk ingestion.
- The schema keeps provenance fields so rejected or low-confidence records can be routed to manual QA.
