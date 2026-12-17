import pymupdf

doc = pymupdf.open("sample.pdf")
print("Pages:", doc.page_count)

for number in range(1, 3):
    text = doc[number].get_text().strip()
    print(f"\n----- Page {number + 1} -----")
    print(text[:400])