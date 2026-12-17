from app.ingest import chunk_pdf

with open("sample.pdf", "rb") as f:
    pages, chunks = chunk_pdf(f.read())

print(f"Pages: {pages}  Chunks: {len(chunks)}")
for ch in chunks[:3]:
    print(f"\n--- chunk {ch.position} (page {ch.page}, {len(ch.text)} characters) ---")
    print(ch.text[:300])