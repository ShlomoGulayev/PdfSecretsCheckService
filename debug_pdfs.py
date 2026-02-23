"""Inspect and test the user's PDF files."""
import pdfplumber
import httpx
import json

for fname in ["test2.pdf", "test3.pdf"]:
    print("=" * 60)
    print(f"FILE: {fname}")
    print("=" * 60)

    # Extract text locally
    try:
        with pdfplumber.open(fname) as pdf:
            all_text = []
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    all_text.append(text)
                    preview = text[:200].replace("\n", "\\n")
                    print(f"  Page {i+1} text ({len(text)} chars): {preview}")
                else:
                    print(f"  Page {i+1}: (no text extracted)")
            full_text = "\n".join(all_text)
            print(f"  Total text length: {len(full_text)} chars")
    except Exception as e:
        print(f"  Extraction error: {e}")
        full_text = ""

    # Send to inspection service
    print()
    print("  Sending to /inspectPdf ...")
    try:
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
        print(f"  text_length:     {data.get('text_length', 'N/A')}")

        # Show Prompt Security findings if present
        ps = data.get("prompt_security_response", {})
        result = ps.get("result", ps)
        prompt_data = result.get("prompt", {})
        findings = prompt_data.get("findings", {})
        violations = prompt_data.get("violations", [])
        passed = prompt_data.get("passed", "N/A")
        print(f"  PS passed:       {passed}")
        print(f"  PS violations:   {violations}")
        print(f"  PS findings:     {json.dumps(findings, indent=4)}")
    except Exception as e:
        print(f"  Request error: {e}")

    print()
