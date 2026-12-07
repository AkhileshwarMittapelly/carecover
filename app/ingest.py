"""PDF -> page-aware chunks. Masks PII in policy text before it is stored."""
import re
from dataclasses import dataclass, asdict
from pypdf import PdfReader

from .guardrails import mask_pii
from .text import sentences

HEADING = re.compile(r"^\d{1,2}\.(\d{1,2}\.?)?\s+[A-Z][^.]{2,70}$")

@dataclass
class Chunk:
    id: int
    page: int
    heading: str
    text: str

    def as_dict(self):
        return asdict(self)

def extract_pages(path, max_pages: int = 200):
    reader = PdfReader(str(path))
    if len(reader.pages) > max_pages:
        raise ValueError(f"PDF has {len(reader.pages)} pages; the limit is {max_pages}.")
    return [(p.extract_text() or "") for p in reader.pages]

def chunk_pages(pages, target_words: int = 90):
    chunks, cid = [], 0
    for pno, raw in enumerate(pages, start=1):
        heading, body_lines = "", []
        for line in raw.split("\n"):
            line = line.strip()
            if not line:
                continue
            if HEADING.match(line) and len(line.split()) <= 9 and not line.endswith("."):
                heading = line
            else:
                body_lines.append(line)
        body = mask_pii(" ".join(body_lines))[0]
        sents, cur, words = sentences(body), [], 0
        for s in sents:
            cur.append(s)
            words += len(s.split())
            if words >= target_words:
                chunks.append(Chunk(cid, pno, heading, " ".join(cur))); cid += 1
                cur, words = cur[-1:], len(cur[-1].split())   # one-sentence overlap
        if cur and (not chunks or chunks[-1].page != pno or " ".join(cur) != chunks[-1].text):
            chunks.append(Chunk(cid, pno, heading, " ".join(cur))); cid += 1
    return chunks

def ingest_pdf(path, max_pages: int = 200):
    pages = extract_pages(path, max_pages)
    if sum(len(p.strip()) for p in pages) < 200:
        raise ValueError("No readable text found. Scanned PDFs need OCR first.")
    return len(pages), chunk_pages(pages)
