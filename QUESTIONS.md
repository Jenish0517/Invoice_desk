# Questions & Assumptions

| Question for the council | Prototype assumption |
| --- | --- |
| Which invoices and fields are mandatory? Are purchase order, cost centre, VAT registration, payment terms or service dates required? | Capture supplier, invoice number, issue and due dates, GBP, line items, subtotal, VAT and total. |
| Can the finance team provide redacted examples of frequent layouts and the hardest scans? How common are multipage PDFs, mixed scans, credit notes and multiple invoices per file? | One English GBP invoice per file, up to five pages or 10 MB. Credits, mixed currencies and complex tables require another workflow. |
| How should ambiguous dates, per-line rounding, discounts, shipping and exempt VAT be handled? | Leave ambiguous dates blank. Require positive invoices and quantities, standard two-decimal GBP amounts and per-line half-up rounding. Require missing tax to be checked before a clerk enters zero. |
| Which supplier identifier should be used, and can the system query historical invoices, voids and payments? | Assume a normalized supplier name and invoice number are a preliminary match. Check only this browser’s approvals and compare the uploaded file hash. |
| What steps must a clerk complete before sign-off? Who can resolve a duplicate, and is a second approver required? | Every clerk must compare the full source. Validation errors and duplicates block approval. Exceptions and escalations are handled outside the app. |
| Which system receives the approved record, and how should imports handle retries? | Export one reviewed JSON file by hand. Prototype approval has no effect on payment. |
| What data can leave council devices? What are the retention, audit, access and deletion requirements? | Process files locally, delete server-side temporary files after extraction and keep approval fingerprints in the local browser. Demonstrate with synthetic data until council controls are agreed. |
| What volumes, scan quality, accessibility requirements and accuracy targets define a successful pilot? | Process one invoice at a time, with keyboard-accessible form controls and source review. Synthetic examples validate basic behavior. A representative pilot is needed to measure accuracy and time saved. |
