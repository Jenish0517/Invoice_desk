# Verification log

The fixture generator defines the intended source values. I passed each committed file through the application’s HTTP request handler in memory, examined the returned fields and OCR text, and ran the same JavaScript reconciliation and duplicate checks used by the review screen. Run [verify.py](verify.py) with Python and Node.js to reproduce these results.

| Invoice | What I checked | Observed result |
| --- | --- | --- |
| 01 · Clean text PDF | Compared all eight fields and both lines with the fixture. Confirmed £60.00 + £12.00 = £72.00. | All matched and checks passed. The review form requires source confirmation. |
| 02 · Inconsistent total | Printed £73.00 with a £60.00 subtotal and £12.00 VAT. Ran the checks before and after supplying a corrected £72.00 in the test. | Extraction preserved the printed £73.00. Reconciliation blocked approval. The test correction cleared the blocker. A real source inconsistency needs supplier clarification. |
| 03 · Ambiguous issue date | Compared the extracted field and evidence with the printed `04/05/2026`. | The date field was blank and the printed date remained in the evidence. The missing date blocked approval. |
| 04 · Re-saved duplicate | Compared its SHA-256 with 01 and checked both files with 01 in the test approval history. | Hashes differed. The re-saved file was blocked by supplier and invoice number. Re-uploading 01 was blocked by exact file hash. |
| 05 · Skewed, blurred JPEG | Compared the OCR result with a two-degree rotated, blurred and compressed source. | Both lines and all header values extracted. OCR prompted source review. |
| 06 · Image-only PDF with no due date | Compared OCR output and parsed rows with the two printed lines. | The due date was absent on the source. OCR read the second line amount as `24 .00`, so the line failed to parse, and the line sum did not match £60.00. Both failures blocked approval. |
| 07 · Conflicting totals | Compared the printed invoice total £72.00 and amount due £92.00. | The parser selected the first value and prompted a human look. The discrepancy requires comparison with the original and may require supplier clarification. |

The handler returned the page, JavaScript, stylesheet and sample. It rejected an unsupported file and an invalid PDF with controlled error responses. The tests use an in-memory request connection because TCP socket creation is restricted in the execution environment. Approval history in the duplicate tests is seeded in memory. Browser storage, downloads and the full workflow over localhost were not verified here.
