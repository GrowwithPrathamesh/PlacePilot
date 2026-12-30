"""Resume upload, PDF validation, PII scrubbing, and AI extraction pipeline."""

import re
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from .models import ResumeDocument, StudentProfile


EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}")
ADDR_LINE_RE = re.compile(r"(?i)(?:address|addr|location)\s*[:\-]\s*.+")


def scrub_pii(text: str) -> str:
    """Remove email addresses, phone numbers, and obvious address lines before AI calls."""
    cleaned = EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    cleaned = PHONE_RE.sub("[PHONE_REDACTED]", cleaned)
    cleaned = ADDR_LINE_RE.sub("Address: [REDACTED]", cleaned)
    return cleaned


def extract_pdf_text(file_path: str | Path) -> tuple[str, int]:
    """Extract text from PDF using PyMuPDF. Returns (text, page_count)."""
    try:
        import pymupdf as fitz  # PyMuPDF 1.24+
    except ImportError:
        try:
            import fitz  # Older PyMuPDF alias
        except ImportError as exc:
            raise ValidationError("PyMuPDF is not installed on the server.") from exc

    try:
        doc = fitz.open(str(file_path))
    except Exception as exc:
        raise ValidationError("We could not read this PDF file. It may be corrupt or password-protected.") from exc

    try:
        if getattr(doc, "needs_pass", False):
            raise ValidationError("Password-protected PDFs are not supported. Please upload an unlocked PDF.")
        page_count = doc.page_count
        max_pages = int(getattr(settings, "MAX_RESUME_PAGES", 3))
        if page_count > max_pages:
            raise ValidationError(f"Resume has {page_count} pages. Maximum allowed is {max_pages} pages.")
        pages = [page.get_text("text") or "" for page in doc]
        text = "\n".join(pages).strip()
        return text, page_count
    finally:
        doc.close()


def handle_resume_upload(student: StudentProfile, uploaded_file) -> tuple[ResumeDocument, str | None]:
    """Validate and store a PDF resume securely with a random UUID filename.

    Returns (ResumeDocument, error_code_or_none).
    If text < 200 chars, marks FAILED with 'SCANNED_OR_EMPTY' so no AI call is triggered.
    """
    max_bytes = int(getattr(settings, "MAX_RESUME_BYTES", 5 * 1024 * 1024))
    max_mb = int(getattr(settings, "MAX_RESUME_MB", 5))
    if uploaded_file.size > max_bytes:
        raise ValidationError(f"File too large. Maximum allowed size is {max_mb} MB.")

    original_name = Path(uploaded_file.name or "resume.pdf").name[:255]
    if not original_name.lower().endswith(".pdf"):
        raise ValidationError("Only PDF files are accepted.")

    head = uploaded_file.read(5)
    uploaded_file.seek(0)
    if head != b"%PDF-":
        raise ValidationError("Invalid file content. Please upload a genuine PDF file.")

    safe_name = f"{uuid.uuid4().hex}.pdf"
    resumes_root = Path(settings.RESUMES_ROOT).resolve()
    resumes_root.mkdir(parents=True, exist_ok=True)
    target_path = (resumes_root / safe_name).resolve()
    with target_path.open("wb") as dst:
        for chunk in uploaded_file.chunks():
            dst.write(chunk)

    # Mark previous resumes non-current
    ResumeDocument.objects.filter(student=student, is_current=True).update(is_current=False)

    doc = ResumeDocument.objects.create(
        student=student,
        stored_filename=safe_name,
        original_name=original_name,
        size_bytes=uploaded_file.size,
        status="UPLOADED",
        is_current=True,
    )

    try:
        extracted, _page_count = extract_pdf_text(target_path)
    except ValidationError:
        doc.status = "FAILED"
        doc.save(update_fields=["status"])
        try:
            target_path.unlink(missing_ok=True)
        except Exception:
            pass
        doc.delete()
        raise

    doc.extracted_text = extracted
    doc.extracted_text_length = len(extracted)
    if len(extracted.strip()) < 200:
        doc.status = "FAILED"
        doc.save(update_fields=["extracted_text", "extracted_text_length", "status"])
        return doc, "SCANNED_OR_EMPTY"

    doc.status = "EXTRACTED"
    doc.save(update_fields=["extracted_text", "extracted_text_length", "status"])
    return doc, None
