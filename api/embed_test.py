from app.ai import embed_query, embed_texts

notes = [
    "Office 2013 introduced a flat Metro design and OneDrive saving.",
    "Excel में VLOOKUP फ़ंक्शन से टेबल में वैल्यू खोजी जाती है।",
    "Sunday is a holiday at the institute.",
]
vectors = embed_texts(notes)
print("Embeddings:", len(vectors), "| size of each:", len(vectors[0]))

question = embed_query("VLOOKUP kya hota hai?")
for text, v in zip(notes, vectors):
    score = sum(a * b for a, b in zip(question, v))  # similarity (higher = closer meaning)
    print(f"{score:.2f}  {text[:50]}")