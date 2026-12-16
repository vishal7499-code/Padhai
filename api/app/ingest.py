"""Turns a PDF into small text chunks, each remembering its page number."""
import re
from collections import Counter
from dataclasses import dataclass

import pymupdf

CHUNK_SIZE = 1000  # max characters per chunk
OVERLAP = 150      # characters repeated between neighbouring chunks, so no idea is cut in half
MIN_CHARS = 40     # skip pages with almost no text


@dataclass
class TextChunk:
    page: int      # page number in the PDF (starts at 1)
    position: int  # order of the chunk in the whole book
    text: str


def read_pages(data: bytes) -> list[str]:
    """Raw text of every page. PyMuPDF keeps Hindi matras correct."""
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return [page.get_text() for page in doc]


def repeated_lines(pages: list[str]) -> set[str]:
    """Header/footer lines (like 'BCC Notes | MS Word') that appear on most pages."""
    counts = Counter()
    for page in pages:
        counts.update({line.strip() for line in page.splitlines() if line.strip()})
    limit = max(3, len(pages) // 2)
    # only real text lines (8+ characters with letters), not table marks like '✓' or '—'
    return {line for line, n in counts.items() if n >= limit and len(line) >= 8 and re.search(r"[A-Za-z\u0900-\u097F]", line)}


def clean_page(text: str, skip: set[str]) -> str:
    """Removes headers, empty lines and bare page numbers, and joins the rest into one paragraph."""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and line not in skip and not line.isdigit()]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def split_text(text: str) -> list[str]:
    """Splits long text into chunks of about CHUNK_SIZE characters, ending at a sentence where possible."""
    if len(text) <= CHUNK_SIZE:
        return [text]
    parts: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            # Prefer to end at '. ', '। ' (Hindi full stop), '? ' or '! '
            cut = max(text.rfind(mark, start + CHUNK_SIZE // 2, end) for mark in (". ", "। ", "? ", "! "))
            if cut != -1:
                end = cut + 1
        parts.append(text[start:end].strip())
        if end >= len(text):
            break
        # Start the next chunk a little earlier (overlap), at the beginning of a word
        back = max(end - OVERLAP, start + 1)
        space = text.find(" ", back, end)
        start = space + 1 if space != -1 else back
    return [p for p in parts if p]


def chunk_pdf(data: bytes) -> tuple[int, list[TextChunk]]:
    """Returns (number of pages, list of chunks)."""
    pages = read_pages(data)
    skip = repeated_lines(pages)
    chunks: list[TextChunk] = []
    for number, raw in enumerate(pages, start=1):
        text = clean_page(raw, skip)
        if len(text) < MIN_CHARS:
            continue
        for part in split_text(text):
            chunks.append(TextChunk(page=number, position=len(chunks), text=part))
    return len(pages), chunks