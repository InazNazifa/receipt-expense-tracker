"""Receipt files: check an upload (AC8) and get its text, from a PDF's text layer or by OCR.

Everything happens on the bytes in memory. Nothing is written to disk and the uploaded
file is never opened by anything except Pillow (images) and pdfplumber (PDFs) (AC10).
"""

import io
import os
import shutil
from pathlib import Path

import pdfplumber
import pytesseract
from PIL import Image, ImageFilter, ImageOps

from expenses.validate import MAX_FILE_BYTES

# The first bytes of each file type we accept. A renamed .exe starts with "MZ", so it
# fails this check whatever its name says.
MAGIC_BYTES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".pdf": b"%PDF-",
}
MAX_PDF_PAGES = 5  # a receipt is one or two pages; more pages would break the 10 s target
MIN_TEXT_LAYER_CHARS = 20  # fewer characters than this means a scanned PDF: use OCR
OCR_MIN_WIDTH = 1500  # small images are enlarged to about this width before OCR
WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


def check_receipt_upload(file_name: str, data: bytes) -> str:
    """Check an uploaded receipt and return its kind, 'image' or 'pdf'.
    Raises ValueError with a message for the user if the file cannot be used."""
    suffix = Path(file_name).suffix.lower()
    if suffix not in MAGIC_BYTES:
        raise ValueError(f"'{file_name}' is not a .jpg, .png or .pdf file.")
    if len(data) > MAX_FILE_BYTES:
        size_mb = len(data) / (1024 * 1024)
        raise ValueError(f"The file is {size_mb:.1f} MB. The limit is 5 MB.")
    if not data:
        raise ValueError("The file is empty.")
    if not data.startswith(MAGIC_BYTES[suffix]):
        raise ValueError(f"'{file_name}' is not really a {suffix} file (its content does not "
                         "match the name).")
    if suffix == ".pdf":
        _check_pdf(data)
        return "pdf"
    _check_image(data)
    return "image"


def _check_image(data: bytes) -> None:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()  # decodes every pixel, so a cut-off or damaged file fails here
    except Exception:  # noqa: BLE001 - Pillow raises many error types; all mean "damaged"
        raise ValueError("The image could not be read. It may be damaged.") from None


def _check_pdf(data: bytes) -> None:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
    except Exception:  # noqa: BLE001 - pdfplumber raises many error types; all mean "damaged"
        raise ValueError("The PDF could not be read. It may be damaged.") from None
    if page_count == 0:
        raise ValueError("The PDF has no pages.")
    if page_count > MAX_PDF_PAGES:
        raise ValueError(f"The PDF has {page_count} pages. A receipt can have at most "
                         f"{MAX_PDF_PAGES}.")


def extract_text(file_name: str, data: bytes) -> str:
    """The receipt's text. A PDF with a text layer is read directly; images and scanned
    PDFs go through OCR (AC8). Raises ValueError for a bad file or missing Tesseract."""
    kind = check_receipt_upload(file_name, data)
    if kind == "image":
        with Image.open(io.BytesIO(data)) as image:
            return ocr_image(image)
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        if len(text.strip()) >= MIN_TEXT_LAYER_CHARS:
            return text
        # No text layer: a scanned PDF. Render each page in memory and OCR it.
        pages = [page.to_image(resolution=300).original for page in pdf.pages]
        return "\n".join(ocr_image(page) for page in pages)


def ocr_image(image: Image.Image) -> str:
    """Clean up the image and run Tesseract on it."""
    pytesseract.pytesseract.tesseract_cmd = find_tesseract()
    # psm 4: one column of text of varying sizes, which is how a receipt is laid out.
    return pytesseract.image_to_string(clean_image(image), config="--psm 4")


def clean_image(image: Image.Image) -> Image.Image:
    """Light clean-up that helps Tesseract: upright, grayscale, enlarged if small,
    sharpened and stretched to full contrast."""
    image = ImageOps.exif_transpose(image)  # phone photos store rotation as a tag
    image = image.convert("L")
    if image.width < OCR_MIN_WIDTH:
        scale = OCR_MIN_WIDTH / image.width
        image = image.resize((OCR_MIN_WIDTH, round(image.height * scale)),
                             Image.Resampling.LANCZOS)
    image = image.filter(ImageFilter.SHARPEN)
    return ImageOps.autocontrast(image, cutoff=1)


def find_tesseract() -> str:
    """Path of the Tesseract program: $TESSERACT_CMD, else on PATH, else the usual
    Windows install folder. Raises ValueError if it is not installed."""
    candidates = [os.environ.get("TESSERACT_CMD"), shutil.which("tesseract"),
                  str(WINDOWS_TESSERACT)]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    raise ValueError("Receipt reading is not available: the Tesseract OCR program is not "
                     "installed. You can still add the expense by hand.")
