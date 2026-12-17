from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import List, Tuple

from fastapi import HTTPException, status
from PIL import Image
from pypdf import PdfReader

from app.config import settings


ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
ALLOWED_PDF_EXTENSIONS = {".pdf"}
ALLOWED_TEXT_EXTENSIONS = {".txt", ".md"}


@dataclass
class IngestionResult:
    extracted_text: str
    cleaned_chunks: List[str]
    extraction_method: str
    detected_concepts: List[str]


def clean_text(raw: str) -> str:
    """Normalize extracted text by stripping control characters and extra whitespace."""
    if not raw:
        return ""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    # Remove isolated page numbers like "Page 1 of 5" or standalone digits on a line
    text = re.sub(r"(?im)^\s*(page\s+\d+(\s+of\s+\d+)?|\d{1,3})\s*$", "", text)
    # Collapse excess spaces/newlines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text: str, max_chars: int = 900, overlap_chars: int = 120) -> List[str]:
    """Split cleaned text into overlapping sentence-aware chunks for LLM context."""
    cleaned = clean_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    chunks: List[str] = []
    current = ""

    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(current) + len(sent) + 1 <= max_chars:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
                tail = current[-overlap_chars:] if overlap_chars > 0 else ""
                current = f"{tail} {sent}".strip()
            else:
                chunks.append(sent[:max_chars])
                current = sent[max_chars:]
    if current:
        chunks.append(current)
    return chunks


def extract_candidate_concepts(text: str, fallback_subject: str) -> List[str]:
    """Extract likely concept phrases from text using lightweight NLP heuristics."""
    # Look for capitalized multi-word terms or technical keywords
    candidates = re.findall(r"\b([A-Z][a-zA-Z0-9+-]+(?:\s+[A-Z][a-zA-Z0-9+-]+){0,2})\b", text)
    stop_words = {
        "The", "This", "That", "These", "Those", "When", "Where", "Which", "What",
        "In", "On", "At", "For", "From", "With", "By", "To", "Of", "And", "Or", "An", "A",
        "Figure", "Table", "Slide", "Chapter", "Lecture", "Note", "Example",
    }
    seen = set()
    concepts: List[str] = []
    for item in candidates:
        item = item.strip()
        if item in stop_words or len(item) < 3 or item.lower() in seen:
            continue
        seen.add(item.lower())
        concepts.append(item)
        if len(concepts) >= 8:
            break

    if not concepts:
        concepts = [fallback_subject]
    return concepts


def extract_text_from_pdf_bytes(file_bytes: bytes) -> Tuple[str, str]:
    """Extract text from PDF bytes using pypdf."""
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text: List[str] = []
        for idx, page in enumerate(reader.pages):
            page_txt = page.extract_text() or ""
            if page_txt.strip():
                pages_text.append(f"[Slide/Page {idx + 1}]\n{page_txt.strip()}")
        combined = clean_text("\n\n".join(pages_text))
        if not combined:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No selectable text found in the PDF. If it is a scanned slide, upload it as an image for OCR/Vision extraction.",
            )
        return combined, f"pypdf ({len(reader.pages)} pages)"
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse PDF document: {exc}",
        ) from exc


def extract_text_from_image_bytes(
    file_bytes: bytes,
    filename: str,
    subject_hint: str,
    topic_hint: str = "",
) -> Tuple[str, str]:
    """
    Extract text/concepts from an uploaded image via:
    1) Gemini Vision (when GEMINI_API_KEY is configured),
    2) Local Tesseract OCR (if installed),
    3) Graceful Pillow metadata + topic context fallback so offline demos remain smooth.
    """
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    try:
        img = Image.open(io.BytesIO(file_bytes))
        img.verify()
        img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or corrupted image file: {exc}",
        ) from exc

    width, height = img.size

    # 1. Try Gemini Vision if key available
    if settings.GEMINI_API_KEY and settings.LLM_PROVIDER in ("auto", "gemini"):
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                "Extract all readable text, formulas, diagrams, and key educational concepts "
                f"from this lecture image (Subject: {subject_hint}). Return clean plain text."
            )
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=[
                    types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"),
                    prompt,
                ],
            )
            vision_text = clean_text(response.text or "")
            if vision_text:
                return vision_text, f"gemini-vision ({settings.GEMINI_MODEL})"
        except Exception:
            pass

    # 2. Try local pytesseract if available
    try:
        import pytesseract  # type: ignore

        ocr_text = clean_text(pytesseract.image_to_string(img))
        if ocr_text and len(ocr_text) > 15:
            return ocr_text, "tesseract-ocr"
    except Exception:
        pass

    # 3. Graceful structured fallback for offline environments without Tesseract/API key
    hint_label = topic_hint.strip() or subject_hint.strip() or "Lecture Visual"
    fallback_text = clean_text(
        f"Extracted Visual Lecture Material from {filename} ({width}x{height}px).\n"
        f"Primary Topic: {hint_label} in {subject_hint}.\n"
        f"Note: External Vision API / Tesseract binary is not configured in this environment, "
        f"so structured context for '{hint_label}' was synthesized for instant question drafting. "
        f"Faculty can review or edit the extracted notes before generating questions."
    )
    return fallback_text, "offline-image-context-fallback"


def ingest_material(
    *,
    source_type: str,
    title: str,
    track: str,
    subject: str,
    topic_or_text: str = "",
    file_bytes: bytes | None = None,
    filename: str | None = None,
) -> IngestionResult:
    """Unified modular ingestion pipeline: extract -> clean -> chunk."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if file_bytes is not None and len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    ext = ""
    if filename and "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].lower()

    if source_type == "pdf":
        if ext and ext not in ALLOWED_PDF_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file extension for PDF upload. Please upload a .pdf file.",
            )
        extracted, method = extract_text_from_pdf_bytes(file_bytes or b"")
    elif source_type == "image":
        if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image format. Allowed: PNG, JPG, JPEG, WEBP, BMP.",
            )
        extracted, method = extract_text_from_image_bytes(
            file_bytes or b"",
            filename=filename or "lecture_slide.png",
            subject_hint=subject,
            topic_hint=topic_or_text or title,
        )
    elif source_type in ("topic", "text"):
        if file_bytes and ext in ALLOWED_TEXT_EXTENSIONS:
            raw_txt = file_bytes.decode("utf-8", errors="ignore")
            extracted = clean_text(raw_txt)
            method = "text-file"
        else:
            extracted = clean_text(topic_or_text)
            method = "direct-input"
        if not extracted or len(extracted) < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter a topic or study material text.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported source_type '{source_type}'.",
        )

    chunks = chunk_text(extracted)
    concepts = extract_candidate_concepts(extracted, fallback_subject=subject or title)
    return IngestionResult(
        extracted_text=extracted,
        cleaned_chunks=chunks,
        extraction_method=method,
        detected_concepts=concepts,
    )
