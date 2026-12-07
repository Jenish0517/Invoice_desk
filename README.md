# Invoice Desk: Jenish

## The problem, in my words

Council accounts staff spend time copying supplier invoices into a payment system. A typo can change what gets paid, and a re-sent invoice can slip through twice. I built a review tool that puts the extracted data next to the original invoice so a clerk can check it before handing it off for payment.

## Questions I asked (and the answers), and questions I'd still ask

I had the challenge brief as my source. It confirmed that invoices arrive as PDFs and scans, that staff enter them manually, and that a duplicate payment had already occurred. I did not interview the council or receive answers beyond the brief.

I’d ask which fields the payment system requires, whether there’s a supplier ID and historical invoice register to check for duplicates, who can resolve exceptions, and where invoice data is allowed to be processed. I’d also ask for redacted examples of the hardest scans and their expected results. The [Questions & Assumptions note](QUESTIONS.md) records the full list and the decisions I made in the meantime.

## Assumptions I made

- The prototype handles one English-language GBP invoice per file. It expects positive invoices and recognizable labels for dates, line items, subtotal, VAT and total.
- The clerk compares every invoice with its source. Missing fields, invalid values, arithmetic discrepancies and duplicates can block approval. Ambiguous dates are left blank for manual review.
- The workflow ends with a reviewed JSON file. Duplicate detection uses approvals in the current browser profile, so it cannot check other clerks’ approvals or historical payments.
- Files are processed on the local machine and the server deletes temporary upload files after extraction. Browser storage keeps normalized supplier and invoice identifiers, file hashes and approval timestamps.

## What I built and how to run it

Invoice Desk extracts embedded text from PDFs with Poppler and uses Tesseract neural OCR for scans and PDF pages with sparse text. The review screen shows the original invoice, extracted values and source text. The clerk can edit the fields and line items, resolve blockers, confirm the source check and download JSON.

The app reconciles line items and totals using integer pence. It checks for duplicates by SHA-256 file hash and by normalized supplier name plus invoice number. A plausible OCR error can still pass these checks. Wrapped rows, credits, discounts, split tax and unusual layouts may need manual handling.

Install Python 3.10+, Poppler and Tesseract with English data. On Debian or Ubuntu the native packages are `poppler-utils tesseract-ocr tesseract-ocr-eng`. The app has no Python package dependencies.

```sh
python3 app.py
```

Open `http://127.0.0.1:8765` in a current browser with Web Locks and local storage. Upload a PDF, PNG or JPEG up to 10 MB, or select **Try a sample invoice**. PDFs are limited to five pages. Review the fields against the original, record approval, and download the JSON before opening another invoice. Reload the sample after approving it to try duplicate detection.

The available Sites runtime could not run the native Poppler and Tesseract commands, so the prototype runs locally.

## How I checked it works

I tested seven synthetic invoices by passing the files through the HTTP handler and running the same JavaScript checks used in the review form. Cases included a clean PDF, a mismatched total, an ambiguous date, a re-saved duplicate, a skewed JPEG, an image-only PDF and conflicting totals.

The image-only PDF exposed an OCR failure. Tesseract read `24.00` as `24 .00`, causing the parser to miss a line item. The line subtotal check flagged the discrepancy. The duplicate checks caught both a byte-for-byte repeat and a re-saved copy with a different hash.

Run `python3 verify.py` with Node.js installed to reproduce the checks. The execution environment blocked localhost TCP connections, so the full browser workflow, browser storage and downloads still need a manual check. [Verification log](VERIFICATION.md)

## How I used AI tools

I used Codex to help implement the prototype, generate synthetic test invoices, write verification checks and document the results. The application uses Tesseract’s neural OCR locally to read scans. Parsing, reconciliation and duplicate detection use deterministic code, and the clerk makes the approval decision.

## What I'd do next with more time

I’d test the workflow with clerks using redacted council invoices and measure extraction errors and review time. I’d use their results to improve table parsing and exception handling. I’d also connect duplicate checks to the council’s supplier IDs and historical invoice register, then agree on access, retention and approval controls before a pilot.

## Demo: [Terminal walkthrough](demo.mp4)

The current recording runs for 40 seconds and shows the fixture checks and source comparison. A  1 - 2 minute browser walkthrough is still needed for submission. It should show an upload, a flagged exception, review approval and JSON download, followed by a duplicate upload.
