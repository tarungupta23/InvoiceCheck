from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image
from pypdf import PdfReader

from app.core.config import settings

TYPES = {".pdf": "application/pdf", ".png": "image/png",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def read_upload(file: UploadFile) -> tuple[bytes, str]:
    # Close Starlette's spooled temporary file even on validation failure.
    with file.file as stream:
        mime = TYPES.get(Path(file.filename or "").suffix.lower())
        if not mime or file.content_type != mime:
            raise HTTPException(415, "Expected PDF, PNG or JPEG")
        limit = settings.MAX_UPLOAD_MB * 1024 * 1024
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, "Upload exceeds size limit")
    try:
        if mime == "application/pdf":
            pdf = PdfReader(BytesIO(data), strict=True)
            if pdf.is_encrypted or not pdf.pages:
                raise ValueError
            if len(pdf.pages) > settings.MAX_UPLOAD_PAGES:
                raise HTTPException(413, "Too many pages")
        else:
            fmt = "PNG" if mime == "image/png" else "JPEG"
            with Image.open(BytesIO(data), formats=[fmt]) as image:
                if image.width * image.height > 25_000_000 or getattr(image, 'is_animated', False):
                    raise ValueError
                image.verify()
            with Image.open(BytesIO(data), formats=[fmt]) as image:
                image.load()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Invalid, encrypted or unsupported document") from None
    return data, mime
