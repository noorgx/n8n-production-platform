"""Test invoices as real PDFs (reportlab): two layouts that parse, one that does not."""
import pathlib
import sys

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures")
OUT.mkdir(parents=True, exist_ok=True)
DOCS = {
    "acme-1001.pdf": ["From: Acme Supplies Ltd", "Invoice No: INV-1001", "Date: 2026-12-01", "Item: 40 x paper reams", "Total due: EUR 1,240.50"],
    "globex-77.pdf": ["Vendor: Globex GmbH", "Invoice Number: G-77", "Invoice Date: 2026-12-03", "Consulting, 3 days", "Total: USD 3600.00"],
    "unreadable.pdf": ["Thanks for your order!", "Please pay within 30 days."],
}
for name, lines in DOCS.items():
    c = canvas.Canvas(str(OUT / name), pagesize=A4)
    y = 800
    for line in lines:
        c.drawString(72, y, line)
        y -= 20
    c.save()
print(sorted(p.name for p in OUT.glob("*.pdf")))
