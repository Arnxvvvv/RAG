from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from .chunking import clean_text

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown", ".docx"}


class DocumentError(ValueError):
    """Raised when a document cannot be parsed."""


def display_name(filename: str) -> str:
    name = Path(filename).name.strip()
    return (name or "notes.txt")[:200]


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_pdf(data: bytes) -> list[tuple[int, str]]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise DocumentError(
            "PDF support needs pypdf. Run: pip install -r requirements.txt"
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise DocumentError(
                    "This PDF is password-protected. Remove the password and try again."
                ) from exc

        pages: list[tuple[int, str]] = []
        for number, page in enumerate(reader.pages, start=1):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            text = clean_text(text)
            if text:
                pages.append((number, text))
        return pages
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError(f"Could not read this PDF: {exc}") from exc


def _extract_docx(data: bytes) -> list[tuple[int, str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            xml = archive.read("word/document.xml")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise DocumentError("That file does not look like a valid .docx document.") from exc

    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError as exc:
        raise DocumentError("The .docx file contains unreadable XML.") from exc

    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs: list[str] = []
    for paragraph in root.iter(f"{namespace}p"):
        pieces = [
            node.text or ""
            for node in paragraph.iter(f"{namespace}t")
        ]
        line = "".join(pieces).strip()
        if line:
            paragraphs.append(line)

    text = clean_text("\n".join(paragraphs))
    return [(1, text)] if text else []


def extract_pages(filename: str, data: bytes) -> list[tuple[int, str]]:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentError(f"Unsupported file type. Supported types: {supported}")

    if extension == ".pdf":
        pages = _extract_pdf(data)
    elif extension == ".docx":
        pages = _extract_docx(data)
    else:
        text = clean_text(_decode_text(data))
        pages = [(1, text)] if text else []

    if not pages:
        raise DocumentError(
            "No readable text was found. Scanned PDFs need OCR before uploading."
        )
    return pages