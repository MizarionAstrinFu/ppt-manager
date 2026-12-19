from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project, Version, User
from app.schemas import VersionOut, RollbackRequest
from app.auth.deps import get_current_user
from app.versions import service
from app.projects.service import require_project_member

router = APIRouter(prefix="/api", tags=["版本"])


@router.get("/projects/{project_id}/versions", response_model=list[VersionOut])
def list_versions(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_member(db, project_id, current_user.id)
    versions = (
        db.query(Version)
        .filter(Version.project_id == project_id)
        .order_by(Version.version_number.desc())
        .all()
    )
    return [_version_to_out(v, db) for v in versions]


@router.get("/versions/{version_id}/download")
def download_version(
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = db.query(Version).filter(Version.id == version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="版本不存在")

    require_project_member(db, version.project_id, current_user.id)

    from pathlib import Path
    if not Path(version.file_path).exists():
        raise HTTPException(status_code=400, detail="版本文件已丢失")

    from app.projects.service import get_filename_stem
    project = db.query(Project).filter(Project.id == version.project_id).first()
    stem = get_filename_stem(project) if project else "底板"
    download_name = f"{stem}_v{version.version_number}.pptx"

    return FileResponse(
        path=version.file_path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=download_name,
    )


@router.post("/projects/{project_id}/rollback", response_model=VersionOut)
def rollback(
    project_id: int,
    body: RollbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = service.rollback_to_version(db, project_id, body.version_id, current_user.id)
    return _version_to_out(version, db)


def _version_to_out(version: Version, db: Session) -> VersionOut:
    merger = db.query(User).filter(User.id == version.merged_by).first() if version.merged_by else None
    return VersionOut(
        id=version.id,
        project_id=version.project_id,
        version_number=version.version_number,
        description=version.description,
        merged_by=version.merged_by,
        merger_name=merger.username if merger else None,
        is_current=version.is_current,
        created_at=version.created_at,
    )
