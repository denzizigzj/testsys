import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

ALLOWED_MIME = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/pdf",
    "text/plain",
    "text/x-python",
    "application/x-python-code",
    "application/zip",
    "application/x-zip-compressed",
}


def uploads_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload(session_id: int, question_id: int, upload: UploadFile) -> tuple[str, str, str]:
    if not upload.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Имя файла обязательно")

    content = upload.file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Файл слишком большой (макс. {settings.MAX_UPLOAD_SIZE_MB} МБ)",
        )

    mime = upload.content_type or "application/octet-stream"
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Тип файла не поддерживается: {mime}")

    ext = Path(upload.filename).suffix or ""
    rel_dir = Path(str(session_id)) / str(question_id)
    dest_dir = uploads_root() / rel_dir
    dest_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = dest_dir / stored_name
    dest_path.write_bytes(content)

    rel_path = str(rel_dir / stored_name).replace("\\", "/")
    return rel_path, upload.filename, mime


def resolve_upload_path(rel_path: str) -> Path:
    full = (uploads_root() / rel_path).resolve()
    if not str(full).startswith(str(uploads_root().resolve())):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path")
    return full
