
# The Invoice That Almost Got Paid — InvoiceGuard

**Challenge:** SmartDocs Careers — Associate Developer, Early Careers  
**Application:** AI-assisted invoice extraction and clerk review tool

## 1. The problem, in my words
A city council receives many supplier invoices as PDFs and scans. Manual retyping can introduce errors, and duplicate payments can occur. InvoiceGuard extracts common invoice fields, checks basic consistency and possible duplicates, and highlights records that need a person to review them.

## 2. Questions I would ask the council
1. Which file formats and maximum file sizes must be supported?
2. Which currencies and date formats are used?
3. Should duplicate detection use supplier + invoice number, amount + date, or another rule?
4. What confidence threshold should trigger manual review?
5. How long should invoice files and extracted data be retained?
6. Are there privacy, encryption, audit and access-control requirements?

No customer answers were supplied with the challenge. The implementation therefore uses the assumptions below.

## 3. Assumptions made
- Initial supported uploads: PDF, PNG, JPG/JPEG and TIFF, up to 12 MB.
- Text-based PDFs are parsed directly. Scanned PDFs and images use Tesseract OCR.
- Duplicate checks compare exact file hash and normalized supplier + invoice number.
- Vendor, invoice number, invoice date and total are required for a record to avoid an automatic review flag.
- Subtotal + tax is compared with total when all three values are present.
- The status is a review aid only. No invoice is automatically approved or paid.
- This is a local demonstration, not a production finance system. Authentication, role-based permissions, encryption, retention controls and audit logging need to be added before real deployment.

## 4. What I built and how to run it

### Requirements
- Python 3.10+
- Tesseract OCR installed and available on PATH for image/scanned-PDF OCR
- Poppler installed and available on PATH for scanned-PDF conversion
- For ordinary text-based PDFs, PyMuPDF is sufficient; Tesseract/Poppler are not needed.

### Windows setup
```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

### macOS/Linux setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

### Project structure
```text
smartdocs_invoice_challenge/
├── app.py
├── invoice_parser.py
├── requirements.txt
├── README.md
├── sample_invoices/
├── tests/
├── templates/
│   ├── base.html
│   ├── index.html
│   └── detail.html
├── static/
│   └── style.css
└── uploads/             # created automatically; do not commit real invoices
```

## 5. How I checked it works
Run automated tests:
```bash
pytest -q
```
The tests exercise extraction from sample invoice text and validation rules. For a full manual test, run the web app and upload each sample PDF from `sample_invoices/`. Check the extracted values against the visible source invoice.

### Verification log — five sample cases
| Test | Input | Expected behavior |
|---|---|---|
| 1 | Clean invoice PDF | Extract supplier, invoice number, date and total |
| 2 | Invoice with tax and subtotal | Flag if subtotal + tax differs from total |
| 3 | Invoice missing invoice number | Mark for human review |
| 4 | Same exact file uploaded twice | Warn and open the original record |
| 5 | Same supplier and invoice number in a different file | Flag possible duplicate |

**Known limitation:** OCR quality depends on scan clarity, rotation, handwriting, table layout and installed OCR language data. The parser uses practical label/regular-expression heuristics, not a trained invoice AI model. Always verify against the source document.

## 6. How I used AI tools
AI assistance may be used to plan the application, scaffold code, explain errors and improve documentation. Any generated code and extracted output must be reviewed and tested. Do not claim an AI tool was used unless that accurately describes your process.

## 7. What I would do next with more time
- Add a real document-understanding model and field-level confidence scores.
- Improve line-item table extraction and support more date/currency formats.
- Add user login, roles, audit history and secure file storage.
- Add configurable duplicate rules and a human approval workflow.
- Add privacy controls, encryption, monitoring and deployment hardening.

## 8. Demo
Add your own 3–5 minute screen recording link here after you run and test the application.
https://drive.google.com/file/d/1FPYbar2R6zli2h9i-8JQPFrJig10oV1N/view?usp=sharing
