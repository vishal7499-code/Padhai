from pypdf import PdfReader

reader = PdfReader("sample.pdf")
print("Pages:", len(reader.pages))

for number, page in enumerate(reader.pages[:3], start=1):
    text = (page.extract_text() or "").strip()
    print(f"\n----- Page {number} ({len(text)} characters) -----")
    print(text[:400])