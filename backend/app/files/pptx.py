import os

from fastapi import HTTPException, UploadFile
from pptx import Presentation

from app.config import settings


def inspect_pptx(file: UploadFile) -> int:
    """Check an uploaded presentation, its size, and its page count."""
    if not (file.filename or "").lower().endswith(".pptx"):
        raise HTTPException(status_code=400, detail="仅支持 .pptx 文件")

    try:
        file.file.seek(0, os.SEEK_END)
        if file.file.tell() > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail=f"文件过大，超过 {settings.MAX_UPLOAD_SIZE_MB}MB 上限",
            )
        file.file.seek(0)
        page_count = len(Presentation(file.file).slides)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail="无法读取 PowerPoint 文件，请确认文件未损坏",
        ) from error
    finally:
        file.file.seek(0)

    if page_count < 1:
        raise HTTPException(status_code=400, detail="PowerPoint 文件至少要包含一页")

    return page_count
