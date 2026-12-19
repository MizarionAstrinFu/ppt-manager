import re
import shutil
from datetime import datetime
from app.timestamps import utc_now
from pathlib import Path
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Task, Project, ProjectMember


def create_task(
    db: Session,
    project_id: int,
    assigned_to: int | None,
    title: str,
    page_numbers: str,
    edit_type: str,
    insert_position: int | None,
    instructions: str,
    created_by: int,
    is_public: bool = False,
) -> Task:
    """创建任务"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    title = title.strip()
    if not title or len(title) > 200:
        raise HTTPException(status_code=400, detail="任务标题应为 1 到 200 个字符")

    if is_public:
        # 公开任务不指定具体人，assigned_to 存创建者占位（所有逻辑先判 is_public）
        assigned_to = created_by
    else:
        # 验证被分配人是项目成员
        if assigned_to is None:
            raise HTTPException(status_code=400, detail="必须指定被分配人")
        member = (
            db.query(ProjectMember)
            .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == assigned_to)
            .first()
        )
        if not member:
            raise HTTPException(status_code=400, detail="被分配人不是项目成员")

    if edit_type not in ("edit", "insert"):
        raise HTTPException(status_code=400, detail="edit_type 必须是 edit 或 insert")

    from pptx import Presentation

    base_path = settings.upload_path / str(project_id) / "base.pptx"
    if not base_path.exists():
        raise HTTPException(status_code=404, detail="底板文件不存在")
    page_count = len(Presentation(str(base_path)).slides)
    if edit_type == "edit":
        _parse_page_numbers(page_numbers, page_count)

    if edit_type == "insert" and insert_position is None:
        raise HTTPException(status_code=400, detail="insert 类型必须指定 insert_position")

    # 插入位置范围检测（0=最前面，N=第N页后，不能超过总页数）
    if edit_type == "insert":
        if insert_position < 0 or insert_position > page_count:
            raise HTTPException(
                status_code=400,
                detail=f"插入位置必须在 0 到 {page_count} 之间（0=最前面，{page_count}=末尾）",
            )

    task = Task(
        project_id=project_id,
        assigned_to=assigned_to,
        is_public=is_public,
        title=title,
        page_numbers=page_numbers,
        edit_type=edit_type,
        insert_position=insert_position,
        instructions=instructions,
        created_by=created_by,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def submit_task(
    db: Session,
    task_id: int,
    user_id: int,
    file: UploadFile,
) -> Task:
    """提交/再次提交任务（上传编辑后的 PPTX），每次提交保存新文件、不覆盖旧提交"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    project = db.query(Project).filter(Project.id == task.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    is_member = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == task.project_id, ProjectMember.user_id == user_id)
        .first()
        is not None
    )

    from app.projects.service import has_permission
    already_submitted = task.status == "submitted"

    if not is_member:
        raise HTTPException(status_code=403, detail="你不是项目成员，无法提交")

    is_assignee = task.assigned_to == user_id
    if not task.is_public and not is_assignee:
        if not already_submitted:
            raise HTTPException(status_code=403, detail="只能提交分配给自己的任务")
        if not has_permission(project, user_id, "resubmit"):
            raise HTTPException(status_code=403, detail="无权限再次提交（请联系负责人开通）")

    if task.status not in ("pending", "in_progress", "submitted"):
        raise HTTPException(status_code=400, detail=f"任务状态为 {task.status}，无法提交")

    from app.files.pptx import inspect_pptx

    submitted_page_count = inspect_pptx(file)

    if task.edit_type == "edit":
        from pptx import Presentation

        base_path = settings.upload_path / str(task.project_id) / "base.pptx"
        if not base_path.exists():
            raise HTTPException(status_code=404, detail="底板文件不存在")
        total_pages = len(Presentation(str(base_path)).slides)
        expected_page_count = len(_parse_page_numbers(task.page_numbers, total_pages))
        if submitted_page_count != expected_page_count:
            raise HTTPException(
                status_code=400,
                detail=f"此任务需要提交 {expected_page_count} 页的 PPTX 文件，当前文件包含 {submitted_page_count} 页",
            )

    # 保存提交文件
    project_dir = settings.upload_path / str(task.project_id)
    task_dir = project_dir / "submissions" / str(task.id)
    task_dir.mkdir(parents=True, exist_ok=True)

    # 时间戳精确到微秒，确保同一个人同一秒内多次提交也不会覆盖旧文件
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{user_id}_task_{task.id}_{timestamp}.pptx"
    file_path = task_dir / filename

    from app.projects.service import save_upload_with_limit
    save_upload_with_limit(file, file_path)

    # 创建提交记录（每次提交保存新记录，不覆盖旧提交）
    from app.models import Submission
    submission = Submission(task_id=task.id, file_path=str(file_path), uploaded_by=user_id)
    db.add(submission)

    # 更新任务状态（submitted_file_path 仍指向最新，向后兼容）
    task.status = "submitted"
    task.submitted_file_path = str(file_path)
    task.updated_at = utc_now()
    db.commit()
    db.refresh(task)

    return task


def record_download(db: Session, task: Task, user_id: int):
    """记录下载（仅公开任务；同一人对同一任务只保留一条，更新时间）"""
    if not task.is_public:
        return
    from app.models import TaskDownload
    existing = (
        db.query(TaskDownload)
        .filter(TaskDownload.task_id == task.id, TaskDownload.user_id == user_id)
        .first()
    )
    if existing:
        existing.downloaded_at = utc_now()
    else:
        db.add(TaskDownload(task_id=task.id, user_id=user_id))
    db.commit()


def delete_task(db: Session, task_id: int, current_user_id: int):
    """取消/删除任务（项目负责人或任务创建者，且任务未合并）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    project = db.query(Project).filter(Project.id == task.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    from app.projects.service import require_project_member
    require_project_member(db, project.id, current_user_id)
    from app.projects.service import has_permission
    has_delete_perm = project and has_permission(project, current_user_id, "delete_task")
    is_creator = task.created_by == current_user_id
    if not (has_delete_perm or is_creator):
        raise HTTPException(status_code=403, detail="无权限删除任务（请联系负责人开通）")

    if task.status == "merged":
        raise HTTPException(status_code=400, detail="已合并的任务不能删除")

    db.delete(task)
    db.commit()


def get_insert_context_pages(db: Session, task: Task) -> list[int]:
    """计算插入任务的前后参考页（前一页和后一页）"""
    from pptx import Presentation
    base_path = settings.upload_path / str(task.project_id) / "base.pptx"
    prs = Presentation(str(base_path))
    page_count = len(prs.slides)

    pos = task.insert_position if task.insert_position is not None else page_count
    context_pages = []
    if pos >= 1:  # 前一页
        context_pages.append(pos)
    if pos + 1 <= page_count:  # 后一页
        context_pages.append(pos + 1)
    return context_pages


def extract_pages(base_pptx_path: str, page_numbers: str, output_path: str) -> str:
    """
    使用 COM 自动化导出指定页为独立 PPTX。
    采用「复制整个文件 → 删除不需要的页」的方式，保留幻灯片母版、
    版式、背景图片、嵌入字体等所有资源（Copy/Paste 会丢失这些）。
    """
    from app.files.powerpoint import open_copy

    output = Path(output_path)
    shutil.copyfile(base_pptx_path, output)
    with open_copy(output) as presentation:
        keep = set(_parse_page_numbers(page_numbers, presentation.Slides.Count))
        for index in range(presentation.Slides.Count, 0, -1):
            if index not in keep:
                presentation.Slides(index).Delete()
        presentation.Save()
    return output_path


def _parse_page_numbers(page_numbers: str, total: int) -> list[int]:
    """解析页码范围字符串，如 '3' 或 '3-5' 或 '1,3,5'"""
    pages = []
    for part in page_numbers.split(","):
        part = part.strip()
        if not re.fullmatch(r"[0-9]{1,9}(?:-[0-9]{1,9})?", part):
            raise HTTPException(status_code=400, detail="页面编号格式无效")
        if "-" in part:
            start, end = part.split("-", 1)
            first, last = int(start), int(end)
        else:
            first = last = int(part)
        if first < 1 or last > total or first > last:
            raise HTTPException(
                status_code=400,
                detail=f"页面编号必须在 1 到 {total} 之间，且起始页不能大于结束页",
            )
        pages.extend(range(first, last + 1))
    if not pages:
        raise HTTPException(status_code=400, detail="请指定至少一个有效页面")
    return sorted(set(pages))
