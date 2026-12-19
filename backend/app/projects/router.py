from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Project, ProjectMember, User
from app.schemas import ProjectOut, MemberOut, JoinProject
from app.auth.deps import get_current_user
from app.projects import service

router = APIRouter(prefix="/api/projects", tags=["项目"])


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    name: str = Form(...),
    description: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = service.create_project(db, name, description, current_user.id, file)
    return _project_to_out(project, db)


@router.get("", response_model=list[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 返回用户参与的所有项目
    member_of = (
        db.query(ProjectMember)
        .filter(ProjectMember.user_id == current_user.id)
        .all()
    )
    projects = [m.project for m in member_of]
    return [_project_to_out(p, db) for p in projects]


@router.post("/join", response_model=ProjectOut)
def join_project(
    body: JoinProject,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """通过项目码加入项目"""
    project = service.join_project(db, body.invite_code, current_user.id)
    return _project_to_out(project, db)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = service.require_project_member(db, project_id, current_user.id)
    return _project_to_out(project, db)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除项目（仅负责人）"""
    service.delete_project(db, project_id, current_user.id)


@router.post("/{project_id}/members", response_model=MemberOut)
def add_member(
    project_id: int,
    username: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = service.add_member(db, project_id, username, current_user.id)
    user = db.query(User).filter(User.id == member.user_id).first()
    return MemberOut(
        id=member.id,
        user_id=member.user_id,
        username=user.username,
        role=member.role,
        joined_at=member.joined_at,
    )


@router.get("/{project_id}/members", response_model=list[MemberOut])
def list_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service.require_project_member(db, project_id, current_user.id)
    members = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id)
        .all()
    )
    result = []
    for m in members:
        user = db.query(User).filter(User.id == m.user_id).first()
        result.append(
            MemberOut(
                id=m.id, user_id=m.user_id, username=user.username,
                role=m.role, joined_at=m.joined_at,
            )
        )
    return result


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    project_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service.remove_member(db, project_id, user_id, current_user.id)


@router.get("/{project_id}/base/download")
def download_base(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = service.require_project_member(db, project_id, current_user.id)
    base_path = service.get_base_pptx_path(db, project_id)
    download_name = project.original_filename if project and project.original_filename else "base.pptx"
    return FileResponse(
        path=str(base_path),
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=download_name,
    )


@router.get("/{project_id}/pages")
def get_page_info(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取底板 PPTX 的页码信息"""
    service.require_project_member(db, project_id, current_user.id)
    from pptx import Presentation

    base_path = service.get_base_pptx_path(db, project_id)
    return {"page_count": len(Presentation(str(base_path)).slides)}


@router.get("/{project_id}/slide-titles")
def get_slide_titles(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取底板每页的标题（用 python-pptx 快速读取，供任务分配时选择页码）"""
    service.require_project_member(db, project_id, current_user.id)
    from pptx import Presentation

    base_path = service.get_base_pptx_path(db, project_id)

    prs = Presentation(str(base_path))
    slides = []
    for i, slide in enumerate(prs.slides, 1):
        title = ""
        if slide.shapes.title:
            title = slide.shapes.title.text.strip()
        if not title:
            for sh in slide.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip():
                    title = sh.text_frame.text.strip().split("\n")[0][:50]
                    break
        slides.append({"index": i, "title": title})

    return {"page_count": len(slides), "slides": slides}


@router.get("/{project_id}/preview.pdf")
def get_preview_pdf(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """使用与其他文件下载相同的认证方式。"""
    from app.preview import service as preview_service

    service.require_project_member(db, project_id, current_user.id)

    pdf_path = preview_service.get_or_create_preview_pdf(db, project_id)

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        headers={
            "Content-Disposition": "inline",  # inline 让浏览器在网页内显示，不下载
            # 禁止缓存，避免合并出新版本后预览仍显示旧版 PDF
            "Cache-Control": "no-store, no-cache, must-revalidate",
        },
    )


@router.get("/{project_id}/permissions")
def get_permissions(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取项目的权限配置（所有权限项 + 是否开放给成员）"""
    project = service.require_project_member(db, project_id, current_user.id)

    enabled = service.get_member_permissions(project)
    return {
        "owner_id": project.owner_id,
        "is_owner": project.owner_id == current_user.id,
        "permissions": [
            {"key": k, "label": v, "enabled": k in enabled}
            for k, v in service.PERMISSIONS.items()
        ],
    }


@router.put("/{project_id}/permissions")
def update_permissions(
    project_id: int,
    body: list[str],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新项目的权限配置（仅负责人）"""
    import json

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="仅项目负责人可设置权限")

    # 过滤掉未知权限项
    valid = set(service.PERMISSIONS.keys())
    permissions = [p for p in body if p in valid]
    project.member_permissions = json.dumps(permissions)
    db.commit()
    return {"message": "权限已更新"}


def _project_to_out(project: Project, db: Session) -> ProjectOut:
    owner = db.query(User).filter(User.id == project.owner_id).first()
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        owner_id=project.owner_id,
        current_version_id=project.current_version_id,
        invite_code=project.invite_code,
        created_at=project.created_at,
        updated_at=project.updated_at,
        owner_name=owner.username if owner else None,
    )
