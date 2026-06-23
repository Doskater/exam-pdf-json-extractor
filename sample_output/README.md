# Sample Output

This folder keeps public-safe aggregate artifacts from a real run against `/Users/admin/Downloads/sample_pdfs`:

- `dataset_profile.csv`
- `quality_report.md`

The full generated `exams.json`, per-PDF JSON files, and PNG crops are intentionally not committed because they may contain third-party exam text and images. Recreate them locally with:

```bash
python3 exam_pdf_extract.py extract \
  --input-dir /Users/admin/Downloads/sample_pdfs \
  --output-dir sample_output \
  --ocr auto \
  --max-assets-per-page 3
```
