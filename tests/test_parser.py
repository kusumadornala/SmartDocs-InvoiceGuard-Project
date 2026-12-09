
from invoice_parser import extract_invoice, validate_invoice
from pathlib import Path

def test_extract_fields_from_text_pdf(tmp_path):
    import fitz
    p=tmp_path/"invoice.pdf"
    doc=fitz.open()
    page=doc.new_page()
    page.insert_text((60,70),"Vendor: Acme Office Supplies\nInvoice Number: AC-1042\nInvoice Date: 2026-11-01\nDue Date: 2026-11-30\nCurrency: USD\nSubtotal: $100.00\nTax: $10.00\nTotal: $110.00")
    doc.save(p); doc.close()
    data=extract_invoice(str(p))
    assert data["vendor"]=="Acme Office Supplies"
    assert data["invoice_number"]=="AC-1042"
    assert data["total"]=="110.00"
    assert validate_invoice(data)==[]

def test_missing_required_field_is_flagged():
    flags=validate_invoice({"vendor":"Acme","invoice_number":None,"invoice_date":"2026-01-01","total":"25"})
    assert any("Invoice number" in f for f in flags)

def test_total_mismatch_is_flagged():
    flags=validate_invoice({"vendor":"Acme","invoice_number":"A1","invoice_date":"2026-01-01","subtotal":"100","tax":"10","total":"120"})
    assert any("does not equal total" in f for f in flags)
