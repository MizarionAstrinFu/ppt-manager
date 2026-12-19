"""合并前校验整个请求，按原页码替换，再从后向前插入新页。"""
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from pptx import Presentation
from sqlalchemy.orm import Session

from app.config import settings
from app.timestamps import utc_now
from app.files.powerpoint import office_lock, open_copy
from app.merges.background import restore_slide_backgrounds
from app.models import Project, Submission, Task, Version
from app.projects.service import get_filename_stem
from app.tasks.service import _parse_page_numbers
from app.versions.service import activate_version


def _plan(tasks: list[Task], selected: dict[int, int], total: int, db: Session):
    edits = {}
    inserts = []
    for task in tasks:
        path = task.submitted_file_path
        if task.id in selected:
            submission = db.query(Submission).filter(
                Submission.id == selected[task.id], Submission.task_id == task.id
            ).first()
            if not submission:
                raise ValueError(f"任务“{task.title}”的指定提交不存在")
            path = submission.file_path
        if not path or not Path(path).is_file():
            raise ValueError(f"任务“{task.title}”的提交文件已丢失")
        path = str(Path(path).resolve())
        count = len(Presentation(path).slides)
        if not count:
            raise ValueError("提交文件至少需要一页")
        if task.edit_type == "edit":
            pages = _parse_page_numbers(task.page_numbers, total)
            if count != len(pages):
                raise ValueError(f"任务“{task.title}”提交的页数与目标页数不一致")
            for index, page in enumerate(pages, 1):
                if page in edits:
                    raise ValueError(f"多个任务修改了第 {page} 页，请分别确认并合并")
                edits[page] = (path, index)
        elif task.edit_type == "insert":
            position = task.insert_position
            if position is None or not 0 <= position <= total:
                raise ValueError("插入位置超出当前底稿范围")
            inserts.append((position, task.id, path, count))
        else:
            raise ValueError("未知的任务类型")
    return edits, sorted(inserts, reverse=True)


def _render(working: Path, total: int, edits: dict, inserts: list):
    # Keep the same ordering in this list and PowerPoint, including all inserted pages.
    sources = [edits.get(page) for page in range(1, total + 1)]
    with open_copy(working) as presentation:
        slides = presentation.Slides
        for page, (path, index) in edits.items():
            # Insert before deleting so even a one-slide presentation stays nonempty.
            if slides.InsertFromFile(path, page, index, index) != 1:
                raise ValueError("PowerPoint 未能完整替换页面")
            slides(page).Delete()
        for position, _, path, count in inserts:
            if slides.InsertFromFile(path, position, 1, count) != count:
                raise ValueError("PowerPoint 未能完整插入页面")
            sources[position:position] = [(path, i) for i in range(1, count + 1)]
        if slides.Count != len(sources):
            raise ValueError("合并结果页数异常")
        presentation.Save()

    replacements = [(page, *source) for page, source in enumerate(sources, 1) if source]
    restore_slide_backgrounds(str(working), replacements)


def merge_tasks(
    project_id: int,
    task_ids: list[int],
    description: str,
    merged_by: int,
    db: Session,
    submission_ids: dict[int, int] | None = None,
) -> Version:
    with office_lock:
        project = db.get(Project, project_id, populate_existing=True)
        if not project:
            raise ValueError("项目不存在")
        base = settings.upload_path / str(project_id) / "base.pptx"
        if not base.is_file():
            raise ValueError("底稿文件不存在")

        selected = submission_ids or {}
        if not task_ids or len(set(task_ids)) != len(task_ids) or set(selected) - set(task_ids):
            raise ValueError("请选择有效且不重复的任务及其提交")
        tasks = db.query(Task).filter(
            Task.id.in_(task_ids), Task.project_id == project_id, Task.status == "submitted"
        ).all()
        if len(tasks) != len(task_ids):
            raise ValueError("部分任务已不存在、不可合并或不属于此项目")

        total = len(Presentation(str(base)).slides)
        edits, inserts = _plan(tasks, selected, total, db)
        latest = db.query(Version).filter(Version.project_id == project_id).order_by(
            Version.version_number.desc()
        ).first()
        number = latest.version_number + 1 if latest else 1
        folder = base.parent / "versions"
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / f"{get_filename_stem(project)}_v{number}.pptx"
        with TemporaryDirectory(dir=folder) as temp:
            working = Path(temp) / "working.pptx"
            shutil.copyfile(base, working)
            _render(working, total, edits, inserts)
            os.replace(working, output)

        for task in tasks:
            task.status = "merged"
            task.updated_at = utc_now()
        version = Version(
            project_id=project_id, version_number=number,
            description=description or f"合并 {len(tasks)} 个任务",
            file_path=str(output), merged_by=merged_by, is_current=False,
        )
        db.add(version)
        activate_version(db, project, version)
        return version
