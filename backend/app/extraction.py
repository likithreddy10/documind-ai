from io import BytesIO
from functools import lru_cache
from pathlib import Path
import re
import math
from threading import Lock
import zipfile
from PIL import Image, ImageOps
from .config import get_settings

EXTENSIONS = {'.pdf', '.docx', '.pptx', '.png', '.jpg', '.jpeg', '.webp'}
MIMES = {
    '.pdf': {'application/pdf'},
    '.docx': {'application/vnd.openxmlformats-officedocument.wordprocessingml.document'},
    '.pptx': {'application/vnd.openxmlformats-officedocument.presentationml.presentation'},
    '.png': {'image/png'}, '.jpg': {'image/jpeg'}, '.jpeg': {'image/jpeg'}, '.webp': {'image/webp'},
}


class DocumentError(ValueError):
    """A safe, user-facing document processing error."""


_ocr_lock = Lock()


@lru_cache(maxsize=1)
def ocr_engine():
    from rapidocr import RapidOCR
    return RapidOCR(params={'EngineConfig.onnxruntime.intra_op_num_threads': 1,
                            'EngineConfig.onnxruntime.inter_op_num_threads': 1,
                            'Global.log_level': 'warning'})


def validate_file(name: str, mime: str | None, data: bytes) -> str:
    ext = Path(name).suffix.lower()
    if ext not in EXTENSIONS or (mime and mime.lower() not in MIMES[ext] | {'application/octet-stream'}):
        raise DocumentError('Unsupported file type. Choose a PDF, DOCX, PPTX, PNG, JPEG or WebP file.')
    if not data or len(data) > get_settings().max_file_size_mb * 1024 * 1024:
        raise DocumentError('The file is empty or exceeds the upload size limit.')
    if ext == '.pdf' and not data.lstrip().startswith(b'%PDF-'):
        raise DocumentError('The file contents do not match the PDF format.')
    if ext in {'.docx', '.pptx'}:
        try:
            with zipfile.ZipFile(BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > 10000 or sum(e.file_size for e in entries) > 150 * 1024 * 1024:
                    raise DocumentError('This document is too large to unpack safely.')
                required = 'word/document.xml' if ext == '.docx' else 'ppt/presentation.xml'
                if required not in archive.namelist():
                    raise DocumentError('The file contents do not match its extension.')
        except zipfile.BadZipFile:
            raise DocumentError('Invalid Office document.') from None
    if ext in {'.png', '.jpg', '.jpeg', '.webp'}:
        try:
            with Image.open(BytesIO(data)) as image:
                expected = {'.png': 'PNG', '.jpg': 'JPEG', '.jpeg': 'JPEG', '.webp': 'WEBP'}[ext]
                if image.format != expected or image.width * image.height > 40_000_000:
                    raise DocumentError('Image format or dimensions are unsupported.')
                image.verify()
        except (OSError, Image.DecompressionBombError):
            raise DocumentError('Invalid image file.') from None
    return ext


def clean_text(text: str) -> str:
    return re.sub(r'\s+', ' ', text.replace('\x00', ' ')).strip()


def ocr(image: Image.Image) -> str:
    image = ImageOps.exif_transpose(image).convert('RGB')
    try:
        with _ocr_lock:
            result = ocr_engine()(image)
        if result.txts:
            return '\n'.join(result.txts)
    except Exception:
        # Tesseract provides a fallback if the bundled OCR engine cannot initialize.
        pass
    import pytesseract
    try:
        return pytesseract.image_to_string(image, timeout=45)
    except pytesseract.TesseractNotFoundError:
        raise DocumentError('OCR could not read this image. Try a clearer image or install Tesseract as a fallback.') from None
    except RuntimeError:
        raise DocumentError('OCR could not finish processing this image.') from None


def extract(path: Path, ext: str) -> list[tuple[int, str]]:
    pages = []
    if ext == '.pdf':
        import pymupdf as fitz
        with fitz.open(path) as pdf:
            if len(pdf) > 500:
                raise DocumentError('PDFs must contain at most 500 pages.')
            for i, page in enumerate(pdf, 1):
                text = page.get_text()
                if len(clean_text(text)) < 20:
                    area = max(1, page.rect.width * page.rect.height)
                    scale = min(1.5, math.sqrt(12_000_000 / area))
                    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                    text = ocr(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
                pages.append((i, clean_text(text)))
    elif ext == '.docx':
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs]
        parts.extend(' | '.join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows)
        pages.append((1, clean_text('\n'.join(parts))))
    elif ext == '.pptx':
        from pptx import Presentation
        deck = Presentation(path)
        for i, slide in enumerate(deck.slides, 1):
            parts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    parts.append(shape.text)
                if shape.has_table:
                    parts.extend(' | '.join(cell.text for cell in row.cells) for row in shape.table.rows)
            pages.append((i, clean_text('\n'.join(parts))))
    else:
        with Image.open(path) as image:
            pages.append((1, clean_text(ocr(image))))
    if not any(text for _, text in pages):
        raise DocumentError('Unable to extract text. Try a text-based document or a clearer image.')
    return pages


def chunk_pages(pages: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    settings = get_settings()
    result = []
    # Word and punctuation spans approximate tokens while preserving original text.
    for page, text in pages:
        tokens = list(re.finditer(r'\w+|[^\w\s]', text, re.UNICODE))
        start = 0
        while start < len(tokens):
            end = min(start + settings.chunk_size, len(tokens))
            result.append((page, len(result), text[tokens[start].start():tokens[end - 1].end()]))
            if end == len(tokens):
                break
            start = end - settings.chunk_overlap
    return result
