"""Convert a snapshot of the current version into a cached PDF."""
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.files.powerpoint import office_lock, open_copy
from app.models import Project, Version


def get_or_create_preview_pdf(db: Session, project_id: int) -> Path:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    version = db.get(Version, project.current_version_id) if project.current_version_id else None
    if not version or version.project_id != project_id or not Path(version.file_path).is_file():
        raise HTTPException(404, "当前版本不存在")

    folder = settings.upload_path / str(project_id)
    pdf_path = folder / f"preview_v{version.version_number}.pdf"
    with office_lock:
        if pdf_path.is_file() and pdf_path.stat().st_size:
            return pdf_path

        with TemporaryDirectory(dir=folder) as workdir:
            source = Path(workdir) / "source.pptx"
            output = Path(workdir) / "preview.pdf"
            shutil.copyfile(version.file_path, source)
            with open_copy(source) as presentation:
                presentation.SaveAs(str(output.resolve()), 32)  # ppSaveAsPDF
            os.replace(output, pdf_path)
    return pdf_path
