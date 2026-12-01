
from pathlib import Path

import cv2
import numpy as np
import pytesseract
import pypdfium2 as pdfium

from PIL import Image, ImageOps
from pypdf import PdfReader
from flask import current_app


MAX_PAGES = 20
MAX_PIXELS = 25000000


def configure_ocr():
    pytesseract.pytesseract.tesseract_cmd = (
        current_app.config["TESSERACT_CMD"]
    )


def preprocess_image(image):

    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image resolution is too large.")

    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")

    array = np.array(image)

    gray = cv2.cvtColor(
        array, cv2.COLOR_RGB2GRAY
    )

    gray = cv2.fastNlMeansDenoising(
        gray, None, 10, 7, 21
    )

    return Image.fromarray(gray)


def extract_image_text(image):

    configure_ocr()

    processed = preprocess_image(image)

    language = current_app.config.get(
        "OCR_LANG", "eng"
    )

    text = pytesseract.image_to_string(
        processed,
        lang=language,
        config="--oem 3 --psm 3",
        timeout=60
    )

    return text.strip()


def extract_pdf_text(path):

    reader = PdfReader(path)

    if reader.is_encrypted:
        raise ValueError(
            "Password-protected PDFs are not supported."
        )

    if len(reader.pages) > MAX_PAGES:
        raise ValueError(
            f"PDF must contain at most {MAX_PAGES} pages."
        )

    results = []

    document = pdfium.PdfDocument(str(path))

    try:

        for index, page in enumerate(reader.pages):

            text = page.extract_text() or ""

            if len(text.strip()) < 40:

                pdf_page = document[index]

                try:
                    bitmap = pdf_page.render(scale=2)

                    try:
                        image = bitmap.to_pil().copy()
                        text = extract_image_text(image)

                    finally:
                        bitmap.close()

                finally:
                    pdf_page.close()

            results.append(
                f"--- Page {index + 1} ---\n{text}"
            )

    finally:
        document.close()

    return "\n\n".join(results).strip()


def extract_text(path):

    path = Path(path)
    extension = path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf_text(path)

    if extension in {".png", ".jpg", ".jpeg"}:

        with Image.open(path) as image:
            return extract_image_text(image)

    raise ValueError("Unsupported file format.")
