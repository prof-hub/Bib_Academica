"""PDF Text Extractor — extrai texto e metadados de PDFs."""
import os
import re
import pdfplumber


def extract_text(pdf_path, max_pages=50):
    """Extract text from PDF. Returns dict with text, pages, metadata."""
    if not os.path.exists(pdf_path):
        return {"error": f"File not found: {pdf_path}"}

    text_pages = []
    metadata = {}

    try:
        with pdfplumber.open(pdf_path) as pdf:
            metadata = pdf.metadata or {}
            total_pages = len(pdf.pages)

            for i, page in enumerate(pdf.pages[:max_pages]):
                page_text = page.extract_text()
                if page_text:
                    text_pages.append(page_text)

        full_text = "\n\n".join(text_pages)

        # Try to extract ISBN from text
        isbn_patterns = [
            r'ISBN[:\s-]*(\d{3}[-\s]?\d[-\s]?\d{2,5}[-\s]?\d{2,5}[-\s]?\d)',
            r'ISBN[:\s-]*(\d{10})',
            r'978[-\s]?\d[-\s]?\d{2,5}[-\s]?\d{2,5}[-\s]?\d',
        ]
        isbn = None
        for pattern in isbn_patterns:
            match = re.search(pattern, full_text[:5000])  # Check first pages
            if match:
                isbn = re.sub(r'[-\s]', '', match.group(0).replace('ISBN', '').strip())
                break

        # Try to extract title from metadata or first lines
        title = metadata.get('Title', '') or metadata.get('title', '')
        if not title and text_pages:
            # First non-empty line of first page
            for line in text_pages[0].split('\n'):
                line = line.strip()
                if len(line) > 10 and len(line) < 200:
                    title = line
                    break

        author = metadata.get('Author', '') or metadata.get('author', '')

        return {
            "path": pdf_path,
            "filename": os.path.basename(pdf_path),
            "title": title,
            "author": author,
            "isbn": isbn,
            "total_pages": total_pages,
            "extracted_pages": len(text_pages),
            "text": full_text,
            "text_length": len(full_text),
            "metadata": metadata,
        }

    except Exception as e:
        return {"error": str(e), "path": pdf_path}


def extract_summary(pdf_path, max_chars=8000):
    """Extract a summary-sized chunk of text (first + middle + last sections)."""
    result = extract_text(pdf_path)
    if "error" in result:
        return result

    text = result["text"]
    if len(text) <= max_chars:
        result["summary_text"] = text
    else:
        # First 3000 chars + middle 2000 + last 3000
        first = text[:3000]
        mid_start = len(text) // 2 - 1000
        middle = text[mid_start:mid_start + 2000]
        last = text[-3000:]
        result["summary_text"] = f"{first}\n\n[...MIDDLE...]\n\n{middle}\n\n[...END...]\n\n{last}"

    return result
