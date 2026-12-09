
import os, re
from decimal import Decimal, InvalidOperation

def read_text(path):
    ext=os.path.splitext(path)[1].lower()
    if ext==".pdf":
        try:
            import fitz
            doc=fitz.open(path)
            text="\n".join(page.get_text("text") for page in doc)
            if text.strip(): return text
        except Exception:
            pass
        # Scanned PDF fallback: render pages and OCR with Tesseract.
        try:
            from pdf2image import convert_from_path
            import pytesseract
            pages=convert_from_path(path, dpi=220, first_page=1, last_page=5)
            return "\n".join(pytesseract.image_to_string(p) for p in pages)
        except Exception as exc:
            raise RuntimeError("This PDF has no selectable text. For scanned PDFs install Poppler and Tesseract, then see README. "+str(exc))
    try:
        from PIL import Image
        import pytesseract
        return pytesseract.image_to_string(Image.open(path))
    except Exception as exc:
        raise RuntimeError("Image OCR requires Pillow and Tesseract OCR installed on your computer. "+str(exc))

def clean_value(value):
    return re.sub(r"\s+"," ",value).strip(" :#\t")

def first(patterns, text, flags=re.I|re.M):
    for pattern in patterns:
        m=re.search(pattern,text,flags)
        if m: return clean_value(m.group(1))
    return None

def parse_amount(value):
    if not value: return None
    s=value.replace(",","").replace("$","").replace("₹","").replace("£","").replace("€","").strip()
    m=re.search(r"-?\d+(?:\.\d{1,2})?",s)
    return m.group(0) if m else None

def extract_invoice(path):
    text=read_text(path)
    if not text.strip(): raise RuntimeError("No readable text found. Try a clearer scan or a text-based PDF.")
    vendor=first([r"^(?:vendor|supplier|from|company)\s*[:\-]\s*(.+)$",
                  r"^([A-Z][A-Za-z0-9 &.,'-]{2,})$"],text)
    invoice_no=first([r"(?:invoice\s*(?:no|number|#|id))\s*[:#\-]?\s*([A-Z0-9][A-Z0-9/_\-]+)"],text)
    inv_date=first([r"(?:invoice\s*date|date\s*issued|date)\s*[:\-]\s*([0-9]{1,4}[./\-][0-9]{1,2}[./\-][0-9]{1,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})"],text)
    due_date=first([r"(?:due\s*date|payment\s*due)\s*[:\-]\s*([0-9]{1,4}[./\-][0-9]{1,2}[./\-][0-9]{1,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})"],text)
    total_raw=first([r"(?:grand\s*total|amount\s*due|total\s*due|invoice\s*total|total)\s*[:\-]?\s*([$₹£€]?\s*[\d,]+(?:\.\d{1,2})?)"],text)
    subtotal_raw=first([r"(?:sub\s*total|subtotal)\s*[:\-]?\s*([$₹£€]?\s*[\d,]+(?:\.\d{1,2})?)"],text)
    tax_raw=first([r"(?:tax|vat|gst)\s*[:\-]?\s*([$₹£€]?\s*[\d,]+(?:\.\d{1,2})?)"],text)
    currency="INR" if "₹" in text or re.search(r"\bINR\b",text,re.I) else ("USD" if "$" in text or re.search(r"\bUSD\b",text,re.I) else ("GBP" if "£" in text else ("EUR" if "€" in text else None)))
    # Basic line-item extraction: lines containing description + numeric amount.
    lines=[]
    for line in text.splitlines():
        line=clean_value(line)
        if not line or re.search(r"subtotal|grand total|amount due|invoice total|tax|vat|gst",line,re.I): continue
        m=re.match(r"(.{2,}?)\s{1,}([$₹£€]?\s*[\d,]+\.\d{2})$",line)
        if m: lines.append({"description":m.group(1),"amount":parse_amount(m.group(2))})
    return {"vendor":vendor,"invoice_number":invoice_no,"invoice_date":inv_date,"due_date":due_date,
            "currency":currency,"subtotal":parse_amount(subtotal_raw),"tax":parse_amount(tax_raw),
            "total":parse_amount(total_raw),"line_items":lines,"raw_text":text}

def validate_invoice(data):
    flags=[]
    for field,label in [("vendor","Vendor"),("invoice_number","Invoice number"),("invoice_date","Invoice date"),("total","Total")]:
        if not data.get(field): flags.append(f"{label} could not be confidently extracted; verify manually.")
    try:
        if data.get("subtotal") and data.get("tax") and data.get("total"):
            expected=Decimal(data["subtotal"])+Decimal(data["tax"])
            actual=Decimal(data["total"])
            if abs(expected-actual)>Decimal("0.02"):
                flags.append("Subtotal plus tax does not equal total; check the figures.")
    except (InvalidOperation,TypeError): flags.append("One or more amount fields could not be validated.")
    return flags
