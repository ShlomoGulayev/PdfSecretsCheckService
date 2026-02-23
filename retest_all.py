"""Re-test all 3 PDFs against the live service."""
import httpx
import json
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

for fname in ["test_secret.pdf", "test2.pdf", "test3.pdf"]:
    print("=" * 60)
    print(f"FILE: {fname}")
    print("=" * 60)
    with open(fname, "rb") as f:
        pdf_bytes = f.read()
    resp = httpx.post(
        "http://localhost:8000/inspectPdf",
        files={"file": (fname, pdf_bytes, "application/pdf")},
        data={"site_origin": "https://chatgpt.com"},
        timeout=30,
    )
    data = resp.json()
    print(f"  Status:          {resp.status_code}")
    print(f"  secret_detected: {data['secret_detected']}")
    print(f"  message:         {data['message']}")

    local = data.get("local_scan", {})
    print(f"  local_scan:      detected={local.get('secret_detected')}, findings={json.dumps(local.get('findings', []))}")
    print()
