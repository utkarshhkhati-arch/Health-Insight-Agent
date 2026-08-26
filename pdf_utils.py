import io
from pypdf import PdfReader


class EmptyPdfTextError(Exception):
    """Raised when no extractable text is found (e.g. a scanned image PDF)."""


def extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))

    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            raise ValueError(
                "This PDF is password-protected. Please remove the password and re-upload."
            )

    pages_text = []
    for page in reader.pages:
        text = page.extract_text() or ""
        text = text.strip()
        if text:
            pages_text.append(text)

    full_text = "\n\n".join(pages_text).strip()

    if not full_text:
        raise EmptyPdfTextError(
            "No selectable text was found in this PDF. It may be a scanned image -- "
            "try a report exported directly from your lab's portal instead."
        )

    return full_text
