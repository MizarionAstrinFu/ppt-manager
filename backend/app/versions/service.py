import os
import shutil
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.files.powerpoint import office_lock
from app.models import Project, Version
from app.projects.service import has_permission


def _replace(source: Path, destination: Path):
    """Retry Windows sharing violations without deleting the current base."""
    for attempt in range(6):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.25)


def activate_version(db: Session, project: Project, version: Version):
    base = settings.upload_path / str(project.id) / "base.pptx"
    with TemporaryDirectory(dir=base.parent) as temp:
        previous = Path(temp) / "previous.pptx"
        candidate = Path(temp) / "candidate.pptx"
        shutil.copyfile(version.file_path, candidate)
        if base.exists():
            shutil.copyfile(base, previous)
        replaced = False
        try:
            db.flush()
            db.query(Version).filter(
                Version.project_id == project.id, Version.is_current.is_(True)
            ).update({"is_current": False})
            version.is_current = True
            project.current_version_id = version.id
            db.flush()
            _replace(candidate, base)
            replaced = True
            db.commit()
        except Exception:
            db.rollback()
            if replaced:
                if previous.exists():
                    _replace(previous, base)
                else:
                    base.unlink(missing_ok=True)
            raise
    db.refresh(version)


def rollback_to_version(
    db: Session, project_id: int, version_id: int, current_user_id: int
) -> Version:
    with office_lock:
        project = db.get(Project, project_id)
        if not project:
            raise HTTPException(404, "项目不存在")
        if not has_permission(project, current_user_id, "rollback"):
            raise HTTPException(403, "无权限回滚（请联系负责人开通）")
        version = db.get(Version, version_id)
        if not version or version.project_id != project_id:
            raise HTTPException(404, "版本不存在")
        if version.is_current:
            raise HTTPException(400, "不能回滚到当前版本")
        if not Path(version.file_path).is_file():
            raise HTTPException(400, "版本文件已丢失，无法回滚")
        activate_version(db, project, version)
        return version
