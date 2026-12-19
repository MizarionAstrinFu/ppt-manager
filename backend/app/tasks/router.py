import shutil
import tempfile
from pathlib import Path
from starlette.background import BackgroundTask
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Task, Project, ProjectMember, User
from app.schemas import TaskCreate, TaskOut
from app.auth.deps import get_current_user
from app.tasks import service
from app.projects import service as project_service

router = APIRouter(prefix="/api", tags=["任务"])


def _is_project_member(db: Session, project_id: int, user_id: int) -> bool:
    """判断用户是否是项目成员"""
    return (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
        .first()
        is not None
    )


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: int,
    body: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 验证权限：拥有 create_task 权限的成员可分配任务
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    from app.projects.service import has_permission
    if not has_permission(project, current_user.id, "create_task"):
        raise HTTPException(status_code=403, detail="无权限分配任务（请联系负责人开通）")

    task = service.create_task(
        db, project_id, body.assigned_to, body.title, body.page_numbers,
        body.edit_type, body.insert_position, body.instructions, current_user.id,
        is_public=body.is_public,
    )
    return _task_to_out(task, db)


@router.get("/projects/{project_id}/tasks", response_model=list[TaskOut])
def list_project_tasks(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project_service.require_project_member(db, project_id, current_user.id)
    tasks = db.query(Task).filter(Task.project_id == project_id).all()
    return [_task_to_out(t, db) for t in tasks]


@router.get("/tasks/my", response_model=list[TaskOut])
def my_tasks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy import or_

    tasks = (
        db.query(Task)
        .join(ProjectMember, ProjectMember.project_id == Task.project_id)
        .filter(
            ProjectMember.user_id == current_user.id,
            or_(Task.assigned_to == current_user.id, Task.is_public.is_(True)),
        )
        .order_by(Task.updated_at.desc(), Task.id.desc())
        .all()
    )
    return [_task_to_out(t, db) for t in tasks]


@router.put("/tasks/{task_id}/submit", response_model=TaskOut)
def submit_task(
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = service.submit_task(db, task_id, current_user.id, file)
    return _task_to_out(task, db)


@router.get("/tasks/{task_id}/download-page")
def download_assigned_page(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载任务分配的页面（仅包含指定页的 PPTX）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not _is_project_member(db, task.project_id, current_user.id):
        raise HTTPException(status_code=403, detail="无权访问")

    base_path = project_service.get_base_pptx_path(db, task.project_id)

    if task.edit_type != "edit":
        raise HTTPException(400, "插入任务请下载前后参考页")

    # 下载文件名：原始文件名_第X页.pptx
    from app.projects.service import get_filename_stem
    stem = get_filename_stem(task.project) if task.project else "底板"
    page_label = task.page_numbers.replace(",", "_")
    download_name = f"{stem}_第{page_label}页.pptx"

    return _send_pages(db, task, current_user.id, base_path, task.page_numbers, download_name)


@router.get("/tasks/{task_id}/download-context")
def download_context(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载插入任务的前后参考页（用于了解插入位置的上下文）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not _is_project_member(db, task.project_id, current_user.id):
        raise HTTPException(status_code=403, detail="无权访问")

    if task.edit_type != "insert":
        raise HTTPException(400, "编辑任务请下载分配页")
    context_pages = service.get_insert_context_pages(db, task)
    if not context_pages:
        raise HTTPException(status_code=400, detail="没有可参考的上下文页")

    base_path = project_service.get_base_pptx_path(db, task.project_id)
    page_numbers = ",".join(str(p) for p in context_pages)

    from app.projects.service import get_filename_stem
    stem = get_filename_stem(task.project) if task.project else "底板"
    page_label = page_numbers.replace(",", "_")
    download_name = f"{stem}_第{page_label}页上下文.pptx"

    return _send_pages(db, task, current_user.id, base_path, page_numbers, download_name)


def _send_pages(db: Session, task: Task, user_id: int, base: Path, pages: str, name: str):
    temp = Path(tempfile.mkdtemp(prefix="ppt-manager-"))
    output = temp / "slides.pptx"
    try:
        service.extract_pages(str(base), pages, str(output))
        service.record_download(db, task, user_id)
        return FileResponse(
            path=output,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            filename=name,
            background=BackgroundTask(shutil.rmtree, temp, ignore_errors=True),
        )
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise


@router.get("/tasks/{task_id}/submissions")
def list_submissions(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取任务的所有提交记录（按时间倒序）"""
    from app.models import Submission

    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not _is_project_member(db, task.project_id, current_user.id):
        raise HTTPException(status_code=403, detail="无权访问")

    submissions = (
        db.query(Submission)
        .filter(Submission.task_id == task_id)
        .order_by(Submission.created_at.desc())
        .all()
    )
    result = []
    for s in submissions:
        uploader = db.query(User).filter(User.id == s.uploaded_by).first() if s.uploaded_by else None
        result.append({
            "id": s.id,
            "task_id": s.task_id,
            "uploaded_by": s.uploaded_by,
            "uploader_name": uploader.username if uploader else None,
            "created_at": s.created_at,
        })
    return result


@router.get("/tasks/{task_id}/download-submission")
def download_submission(
    task_id: int,
    submission_id: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载成员的提交文件（submission_id 指定下载某次提交，0 表示最新）"""
    from app.models import Submission
    from pathlib import Path

    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not _is_project_member(db, task.project_id, current_user.id):
        raise HTTPException(status_code=403, detail="无权访问")

    # 定位要下载的文件
    file_path = None
    if submission_id:
        submission = db.query(Submission).filter(Submission.id == submission_id, Submission.task_id == task_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="提交记录不存在")
        file_path = submission.file_path
    else:
        if not task.submitted_file_path:
            raise HTTPException(status_code=404, detail="该任务尚未提交文件")
        file_path = task.submitted_file_path

    if not Path(file_path).exists():
        raise HTTPException(status_code=400, detail="提交文件已丢失")

    from app.projects.service import get_filename_stem
    stem = get_filename_stem(task.project) if task.project else "底板"
    download_name = f"{stem}_任务{task.id}提交.pptx"

    return FileResponse(
        path=file_path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=download_name,
    )


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """取消/删除任务（仅项目负责人）"""
    service.delete_task(db, task_id, current_user.id)


@router.get("/tasks/{task_id}/downloaders")
def list_downloaders(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取公开任务的下载记录（谁下载过这个任务的文件）"""
    from app.models import TaskDownload

    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not _is_project_member(db, task.project_id, current_user.id):
        raise HTTPException(status_code=403, detail="无权访问")

    records = (
        db.query(TaskDownload)
        .filter(TaskDownload.task_id == task_id)
        .order_by(TaskDownload.downloaded_at.desc())
        .all()
    )
    result = []
    for r in records:
        user = db.query(User).filter(User.id == r.user_id).first()
        result.append({
            "user_id": r.user_id,
            "username": user.username if user else None,
            "downloaded_at": r.downloaded_at,
        })
    return result


def _task_to_out(task: Task, db: Session) -> TaskOut:
    if task.is_public:
        assignee_name = "公开任务"
    else:
        assignee = db.query(User).filter(User.id == task.assigned_to).first()
        assignee_name = assignee.username if assignee else None
    return TaskOut(
        id=task.id,
        project_id=task.project_id,
        assigned_to=task.assigned_to,
        is_public=task.is_public,
        assignee_name=assignee_name,
        title=task.title,
        page_numbers=task.page_numbers,
        edit_type=task.edit_type,
        insert_position=task.insert_position,
        instructions=task.instructions,
        status=task.status,
        created_by=task.created_by,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )
