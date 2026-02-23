"""Quick test script for the inspection endpoint."""
import httpx
import json

# Test 1: PDF with AWS secret
print("=" * 60)
print("TEST 1: PDF with AWS secret key")
print("=" * 60)
with open("test_secret.pdf", "rb") as f:
    pdf_bytes = f.read()

resp = httpx.post(
    "http://localhost:8000/inspectPdf",
    files={"file": ("test_secret.pdf", pdf_bytes, "application/pdf")},
    data={"site_origin": "https://chatgpt.com"},
    timeout=30,
)
data = resp.json()
print(f"  Status:          {resp.status_code}")
print(f"  secret_detected: {data['secret_detected']}")
print(f"  message:         {data['message']}")
print(f"  file_name:       {data['file_name']}")
print(f"  file_size:       {data['file_size']}")
print(f"  text_length:     {data['text_length']}")
print(f"  file_hash:       {data['file_hash'][:16]}...")
print()

# Test 2: Create and test a clean PDF
print("=" * 60)
print("TEST 2: Clean PDF (no secrets)")
print("=" * 60)
from reportlab.pdfgen import canvas
import io
buf = io.BytesIO()
c = canvas.Canvas(buf)
c.drawString(72, 720, "This is a completely normal document with no secrets.")
c.drawString(72, 700, "Just a regular report about quarterly sales figures.")
c.save()
clean_bytes = buf.getvalue()

resp2 = httpx.post(
    "http://localhost:8000/inspectPdf",
    files={"file": ("clean_report.pdf", clean_bytes, "application/pdf")},
    data={"site_origin": "https://gemini.google.com"},
    timeout=30,
)
data2 = resp2.json()
print(f"  Status:          {resp2.status_code}")
print(f"  secret_detected: {data2['secret_detected']}")
print(f"  message:         {data2['message']}")
print(f"  file_name:       {data2['file_name']}")
print()

# Test 3: Non-PDF file rejection
print("=" * 60)
print("TEST 3: Non-PDF file rejection")
print("=" * 60)
resp3 = httpx.post(
    "http://localhost:8000/inspectPdf",
    files={"file": ("notes.txt", b"hello world", "text/plain")},
    data={"site_origin": "https://chatgpt.com"},
    timeout=30,
)
print(f"  Status:          {resp3.status_code}")
print(f"  Response:        {resp3.json()}")
print()

# Show log file
print("=" * 60)
print("INSPECTION LOG (last 3 entries)")
print("=" * 60)
try:
    with open("service/inspection_log.jsonl", "r") as f:
        lines = f.readlines()
    for line in lines[-3:]:
        entry = json.loads(line)
        print(f"  [{entry['timestamp']}] {entry['file_name']} -> secret_detected={entry['secret_detected']}, error={entry.get('error')}")
except FileNotFoundError:
    print("  (log file not found)")
