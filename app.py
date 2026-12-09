
import os, re, sqlite3, hashlib, json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from werkzeug.utils import secure_filename
from invoice_parser import extract_invoice, validate_invoice

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "invoices.db")
ALLOWED = {"pdf", "png", "jpg", "jpeg", "tif", "tiff"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL, file_hash TEXT NOT NULL,
            vendor TEXT, invoice_number TEXT, invoice_date TEXT, due_date TEXT,
            currency TEXT, subtotal TEXT, tax TEXT, total TEXT,
            line_items TEXT, raw_text TEXT, status TEXT, flags TEXT,
            created_at TEXT NOT NULL
        )""")

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(65536), b""): h.update(chunk)
    return h.hexdigest()

@app.route("/")
def index():
    with db() as con:
        rows=con.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
    return render_template("index.html", invoices=rows)

@app.route("/upload", methods=["POST"])
def upload():
    f=request.files.get("invoice")
    if not f or not f.filename:
        flash("Choose an invoice file first.", "error"); return redirect(url_for("index"))
    ext=f.filename.rsplit(".",1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED:
        flash("Unsupported file. Upload PDF, PNG, JPG or TIFF.", "error"); return redirect(url_for("index"))
    safe=secure_filename(f.filename)
    stamp=datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    path=os.path.join(UPLOAD_DIR, stamp+"_"+safe)
    f.save(path)
    digest=sha256(path)
    with db() as con:
        duplicate=con.execute("SELECT id FROM invoices WHERE file_hash=?",(digest,)).fetchone()
        if duplicate:
            os.remove(path)
            flash(f"This exact file was already uploaded as invoice record #{duplicate['id']}.", "warning")
            return redirect(url_for("detail", invoice_id=duplicate["id"]))
    try:
        data=extract_invoice(path)
        flags=validate_invoice(data)
        with db() as con:
            same=con.execute("""SELECT id FROM invoices
                WHERE lower(coalesce(vendor,''))=lower(?) AND lower(coalesce(invoice_number,''))=lower(?)
                AND coalesce(invoice_number,'')<>''""",
                (data.get("vendor",""),data.get("invoice_number",""))).fetchone()
            if same: flags.append(f"Possible duplicate: vendor and invoice number match record #{same['id']}.")
            status="Needs human review" if flags else "Ready for clerk review"
            cur=con.execute("""INSERT INTO invoices
                (filename,file_hash,vendor,invoice_number,invoice_date,due_date,currency,subtotal,tax,total,line_items,raw_text,status,flags,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (safe,digest,data.get("vendor"),data.get("invoice_number"),data.get("invoice_date"),
                 data.get("due_date"),data.get("currency"),data.get("subtotal"),data.get("tax"),data.get("total"),
                 json.dumps(data.get("line_items",[])),data.get("raw_text",""),status,json.dumps(flags),
                 datetime.utcnow().isoformat(timespec="seconds")+"Z"))
            new_id=cur.lastrowid
        flash("Invoice processed. Check all extracted fields before making any payment decision.", "success")
        return redirect(url_for("detail", invoice_id=new_id))
    except Exception as e:
        if os.path.exists(path): os.remove(path)
        flash(f"Could not process this file: {e}", "error")
        return redirect(url_for("index"))

@app.route("/invoice/<int:invoice_id>")
def detail(invoice_id):
    with db() as con:
        row=con.execute("SELECT * FROM invoices WHERE id=?",(invoice_id,)).fetchone()
    if not row: return "Invoice not found",404
    item=dict(row); item["line_items"]=json.loads(item["line_items"] or "[]"); item["flags"]=json.loads(item["flags"] or "[]")
    return render_template("detail.html", invoice=item)

@app.route("/invoice/<int:invoice_id>/update", methods=["POST"])
def update(invoice_id):
    fields={k:(request.form.get(k,"").strip() or None) for k in
            ["vendor","invoice_number","invoice_date","due_date","currency","subtotal","tax","total"]}
    try:
        with db() as con:
            old=con.execute("SELECT * FROM invoices WHERE id=?",(invoice_id,)).fetchone()
            if not old: return "Invoice not found",404
            data=dict(old); data.update(fields)
            flags=validate_invoice(data)
            dup=con.execute("""SELECT id FROM invoices WHERE id<>? AND lower(coalesce(vendor,''))=lower(?)
                AND lower(coalesce(invoice_number,''))=lower(?) AND coalesce(invoice_number,'')<>''""",
                (invoice_id,fields["vendor"] or "",fields["invoice_number"] or "")).fetchone()
            if dup: flags.append(f"Possible duplicate: matches record #{dup['id']}.")
            status="Needs human review" if flags else "Ready for clerk review"
            con.execute("""UPDATE invoices SET vendor=?,invoice_number=?,invoice_date=?,due_date=?,currency=?,
                subtotal=?,tax=?,total=?,status=?,flags=? WHERE id=?""",
                (*[fields[k] for k in ["vendor","invoice_number","invoice_date","due_date","currency","subtotal","tax","total"]],
                 status,json.dumps(flags),invoice_id))
        flash("Changes saved. Please verify against the original invoice.", "success")
    except Exception as e: flash(f"Could not save changes: {e}","error")
    return redirect(url_for("detail",invoice_id=invoice_id))

@app.route("/invoice/<int:invoice_id>/delete", methods=["POST"])
def delete(invoice_id):
    with db() as con:
        con.execute("DELETE FROM invoices WHERE id=?",(invoice_id,))
    flash("Invoice record deleted.", "success")
    return redirect(url_for("index"))

@app.errorhandler(413)
def too_large(_):
    flash("File is larger than 12 MB.", "error")
    return redirect(url_for("index"))

init_db()
if __name__ == "__main__":
    app.run(debug=True)
