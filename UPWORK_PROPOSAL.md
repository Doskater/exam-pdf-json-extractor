# Upwork Proposal Draft

Hi,

I can build this as a scalable Python pipeline, not a one-off manual parser. I recently prepared a working demo against a mixed set of real educational PDFs: SAT/ACT-style multiple-choice exams, Cambridge math/physics papers, scanned pages, rotated pages, PISA items with tables/charts, and a two-column layout stress test.

My approach:

- use PyMuPDF for text, page geometry, rotations, and image/vector detection
- map output to a strict JSON schema with page provenance and confidence
- extract answer keys when they are present instead of guessing
- crop diagrams/tables/images into linked PNG assets
- add OCR fallback for scanned pages and mark those records for review
- produce a quality report so low-confidence pages can go to manual QA or a VLM pass

I can start by running the script on your test PDFs and matching your target schema exactly. After validation, I would harden the parser around your recurring PDF templates and add review rules for edge cases such as multi-page questions, dense math formulas, and graphical questions.

Relevant sample deliverables I can show:

- Python CLI batch parser
- structured JSON output
- cropped diagram/table assets
- JSON Schema
- quality report with OCR, rotated-page, and low-confidence warnings
- unit tests for option parsing and answer-key extraction

I would suggest starting with a small validation batch, reviewing the JSON against your schema, then iterating on template-specific accuracy before processing the full library.
