
import os
import pymupdf
import pytesseract
from PIL import Image
from pathlib import Path
from app.merger import merge_claims
tesseract_path = os.getenv("TESSERACT_CMD")

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path


def extract_text(file_path):

    path = Path(file_path)

    if path.suffix.lower() == ".pdf":

        pages = []

        with pymupdf.open(path) as document:

            for page in document:

                text = page.get_text()

                if not text.strip():

                    pixmap = page.get_pixmap(dpi=200)

                    image = Image.frombytes(
                        "RGB",
                        (pixmap.width, pixmap.height),
                        pixmap.samples
                    )

                    text = pytesseract.image_to_string(image)

                pages.append(text)

        return "\n".join(pages)

    elif path.suffix.lower() in [".jpg", ".jpeg", ".png"]:

        with Image.open(path) as image:
            return pytesseract.image_to_string(image)

    else:
        raise ValueError("Unsupported file type")


if __name__ == "__main__":

    file_path = input("Enter document path: ")

    result = extract_text(file_path)

    print(result)
