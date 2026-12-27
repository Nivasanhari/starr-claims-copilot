import os
import threading
from collections import Counter
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

from app.billing import extract_line_items
from app.classifier import classify_document
from app.extractor import extract_claim

if os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]

# Bound peak memory by sharing a single slot for OCR and officer previews.
PDF_LOCK = threading.Lock()
MAX_PIXELS = 20_000_000
MAX_PAGES = 20


def check_size(width, height):
    if width <= 0 or height <= 0 or width * height > MAX_PIXELS or max(width, height) > 16000:
        raise ValueError("Invalid page dimensions")


def recognize(image):
    check_size(*image.size)
    text = pytesseract.image_to_string(image, timeout=30)
    if os.getenv("OCR_RECHECK_BILLS") != "1" or classify_document(text) != "bill":
        return text
    # Linux Tesseract can skip a row in an otherwise legible table.
    original = extract_claim(text)
    total = original["total_billed"]
    lines = extract_line_items(text)
    if not lines or not total or total - sum(row["amount"] for row in lines) <= 1:
        return text
    try:
        retry = pytesseract.image_to_string(image, config="--psm 6", timeout=30)
    except RuntimeError:
        return text
    if classify_document(retry) != "bill" or original != extract_claim(retry):
        return text
    expanded = extract_line_items(retry)
    if round(sum(row["amount"] for row in expanded), 2) != total:
        return text

    def rows(items):
        return Counter((i["name"].casefold(), i["amount"]) for i in items)

    return retry if rows(lines) < rows(expanded) else text


def extract_pages(file_path):
    path = Path(file_path)
    if path.suffix.lower() == ".pdf":
        pages = []
        with PDF_LOCK, pymupdf.open(path) as document:
            if not document.is_pdf or not 1 <= len(document) <= MAX_PAGES or document.needs_pass:
                raise ValueError("Unsupported PDF")
            for page in document:
                check_size(page.rect.width * 200 / 72, page.rect.height * 200 / 72)
                text = page.get_text()
                if not text.strip():
                    pixmap = page.get_pixmap(dpi=200)
                    text = recognize(Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples))
                if len(text) > 100000:
                    raise ValueError("Page text too large")
                pages.append(text)
        return pages
    if path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
        with PDF_LOCK, Image.open(path, formats=["JPEG", "PNG"]) as image:
            return [recognize(image)]
    raise ValueError("Unsupported file type")


def extract_text(file_path):
    return "\n".join(extract_pages(file_path))


if __name__ == "__main__":
    print(extract_text(input("Enter document path: ")))
