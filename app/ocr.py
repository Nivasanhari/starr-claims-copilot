import os
import threading
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

if os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]

PDF_LOCK = threading.Lock()
MAX_PIXELS = 20_000_000
MAX_PAGES = 20


def check_size(width, height):
    if width <= 0 or height <= 0 or width * height > MAX_PIXELS or max(width, height) > 16000:
        raise ValueError("Invalid page dimensions")


def recognize(image):
    check_size(*image.size)
    return pytesseract.image_to_string(image, timeout=30)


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
        with Image.open(path, formats=["JPEG", "PNG"]) as image:
            return [recognize(image)]
    raise ValueError("Unsupported file type")


def extract_text(file_path):
    return "\n".join(extract_pages(file_path))


if __name__ == "__main__":
    print(extract_text(input("Enter document path: ")))
