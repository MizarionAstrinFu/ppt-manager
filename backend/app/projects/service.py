import os
import secrets
import string
import shutil
from pathlib import Path
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Project, ProjectMember, User, Version

# 项目码字符集（排除易混淆的 0/O、1/I）
_CODE_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1I")

# ===== 权限定义 =====
PERMISSIONS = {
    "create_task": "分配任务",
    "delete_task": "删除任务",
    "merge": "合并任务",
    "resubmit": "再次提交（成员可二次提交）",
    "add_member": "邀请成员",
    "remove_member": "移除成员",
    "delete_project": "删除项目",
    "rollback": "回滚版本",
}


def get_member_permissions(project: Project) -> list:
    """获取项目开放给成员的权限列表"""
    try:
        import json
        return json.loads(project.member_permissions or "[]")
    except (ValueError, TypeError):
        return []


def has_permission(project: Project, user_id: int, permission: str) -> bool:
    """检查成员权限，且不授予项目成员以外的用户权限。"""
    if project.owner_id == user_id:
        return True
    if not any(member.user_id == user_id for member in project.members):
        return False
    return permission in get_member_permissions(project)


def require_project_member(db: Session, project_id: int, user_id: int) -> Project:
    """返回项目成员可访问的项目，阻止跨项目读取。"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    if project.owner_id != user_id:
        member = (
            db.query(ProjectMember)
            .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
            .first()
        )
        if not member:
            raise HTTPException(status_code=403, detail="你不是项目成员，无权访问")

    return project


def generate_invite_code(db: Session, length: int = 6) -> str:
    """生成唯一的项目码"""
    while True:
        code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))
        if not db.query(Project).filter(Project.invite_code == code).first():
            return code


def get_filename_stem(project: Project) -> str:
    """获取原始文件名的 stem（去扩展名），用于版本/下载文件命名"""
    stem = Path(project.original_filename).stem if project.original_filename else project.name
    safe = "".join(c for c in (stem or "") if c.isprintable() and c not in '\\\\/:*?"<>|')
    return safe[:80].strip(" .") or "底稿"


def save_upload_with_limit(file: UploadFile, dest_path: Path):
    """带大小限制地保存上传文件，并做原子写入（防止中途失败留下半截文件）"""
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    total = 0

    # 先写临时文件，成功后原子替换到目标路径
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")
    try:
        with open(tmp_path, "wb") as f:
            while True:
                chunk = file.file.read(1024 * 1024)  # 每次读 1MB
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"文件过大，超过 {settings.MAX_UPLOAD_SIZE_MB}MB 上限",
                    )
                f.write(chunk)
        os.replace(tmp_path, dest_path)
    except BaseException:
        # 失败时清理临时文件，不留半截数据
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def create_project(
    db: Session, name: str, description: str, owner_id: int, file: UploadFile
) -> Project:
    """创建项目并上传底板 PPTX"""
    from app.files.pptx import inspect_pptx

    name = name.strip()
    if not 1 <= len(name) <= 100:
        raise HTTPException(400, "项目名称应为 1 到 100 个字符")
    inspect_pptx(file)

    # 创建项目记录（保留原始文件名）
    project = Project(
        name=name,
        description=description,
        owner_id=owner_id,
        invite_code=generate_invite_code(db),
        original_filename=file.filename,
    )
    db.add(project)
    db.flush()
    project_dir = settings.upload_path / str(project.id)
    if project_dir.exists():
        db.rollback()
        raise HTTPException(409, "项目目录已存在，请管理员核对数据库与上传目录的备份")
    project_dir.mkdir(parents=True)

    try:
        # 保存底板文件
        base_path = project_dir / "base.pptx"
        save_upload_with_limit(file, base_path)

        # 创建 v1 版本记录（保存到 versions 目录，命名带原始文件名前缀）
        version_dir = project_dir / "versions"
        version_dir.mkdir(parents=True, exist_ok=True)
        stem = get_filename_stem(project)
        v1_path = version_dir / f"{stem}_v1.pptx"
        shutil.copy2(str(base_path), str(v1_path))

        version = Version(
            project_id=project.id,
            version_number=1,
            description="初始底板",
            file_path=str(v1_path),
            merged_by=owner_id,
            is_current=True,
        )
        db.add(version)
        db.flush()

        # 更新项目当前版本
        project.current_version_id = version.id
        # 创建 owner 成员记录
        member = ProjectMember(project_id=project.id, user_id=owner_id, role="owner")
        db.add(member)
        db.commit()
    except BaseException:
        # 上传/写入中途失败（断网、断电、磁盘满等），回滚项目记录和文件，不留半截数据
        db.rollback()
        shutil.rmtree(project_dir, ignore_errors=True)
        raise

    db.refresh(project)
    return project


def add_member(db: Session, project_id: int, username: str, current_user_id: int) -> ProjectMember:
    """邀请成员加入项目"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if not has_permission(project, current_user_id, "add_member"):
        raise HTTPException(status_code=403, detail="无权限邀请成员（请联系负责人开通）")

    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"用户 '{username}' 不存在")

    existing = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="该用户已是项目成员")

    member = ProjectMember(project_id=project_id, user_id=user.id, role="member")
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


def join_project(db: Session, invite_code: str, user_id: int) -> Project:
    """通过项目码加入项目"""
    code = invite_code.strip().upper()
    project = db.query(Project).filter(Project.invite_code == code).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目码不存在，请检查后重试")

    existing = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project.id, ProjectMember.user_id == user_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="你已是该项目成员")

    member = ProjectMember(project_id=project.id, user_id=user_id, role="member")
    db.add(member)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project_id: int, current_user_id: int):
    """删除项目（仅负责人），级联删除数据库记录和磁盘文件"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if not has_permission(project, current_user_id, "delete_project"):
        raise HTTPException(status_code=403, detail="无权限删除项目（请联系负责人开通）")

    # 删除磁盘文件
    project_dir = settings.upload_path / str(project_id)
    if project_dir.exists():
        shutil.rmtree(project_dir, ignore_errors=True)

    # 先解除 current_version 外键，避免 Project↔Version 循环依赖
    project.current_version_id = None
    db.flush()

    # 删除数据库记录（ORM 级联删除 members/tasks/versions）
    db.delete(project)
    db.commit()


def remove_member(db: Session, project_id: int, user_id: int, current_user_id: int):
    """移除项目成员"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if not has_permission(project, current_user_id, "remove_member"):
        raise HTTPException(status_code=403, detail="无权限移除成员（请联系负责人开通）")

    member = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="该用户不是项目成员")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="不能移除项目负责人")

    db.delete(member)
    project.invite_code = generate_invite_code(db)
    db.commit()


def get_base_pptx_path(db: Session, project_id: int) -> Path:
    """获取项目当前底板 PPTX 路径"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    base_path = settings.upload_path / str(project_id) / "base.pptx"
    if not base_path.exists():
        raise HTTPException(status_code=404, detail="底板文件不存在")
    return base_path
