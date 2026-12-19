from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project, Task, User
from app.schemas import MergeRequest, VersionOut
from app.auth.deps import get_current_user
from app.merges import service
from app.projects.service import require_project_member

router = APIRouter(prefix="/api/projects/{project_id}", tags=["合并"])


@router.post("/merge", response_model=VersionOut)
def merge(
    project_id: int,
    body: MergeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """合并已提交的任务，生成新版本"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    from app.projects.service import has_permission
    if not has_permission(project, current_user.id, "merge"):
        raise HTTPException(status_code=403, detail="无权限合并（请联系负责人开通）")

    try:
        version = service.merge_tasks(
            project_id=project_id,
            task_ids=body.task_ids,
            description=body.description,
            merged_by=current_user.id,
            db=db,
            submission_ids=body.submission_ids,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return _version_to_out(version, db)


@router.get("/merge-preview")
def merge_preview(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """预览将要合并的任务（所有状态为 submitted 的任务）"""
    require_project_member(db, project_id, current_user.id)

    submitted_tasks = (
        db.query(Task)
        .filter(Task.project_id == project_id, Task.status == "submitted")
        .all()
    )

    return {
        "pending_count": len(submitted_tasks),
        "tasks": [
            {
                "id": t.id,
                "title": t.title,
                "page_numbers": t.page_numbers,
                "edit_type": t.edit_type,
                "assigned_to": t.assigned_to,
            }
            for t in submitted_tasks
        ],
    }


def _version_to_out(version, db: Session) -> VersionOut:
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
