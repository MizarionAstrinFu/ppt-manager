from app.timestamps import utc_now
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=utc_now)

    # relationships
    owned_projects = relationship("Project", back_populates="owner", foreign_keys="Project.owner_id")
    memberships = relationship("ProjectMember", back_populates="user")
    assigned_tasks = relationship("Task", back_populates="assignee", foreign_keys="Task.assigned_to")
    created_tasks = relationship("Task", back_populates="creator", foreign_keys="Task.created_by")


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    current_version_id = Column(Integer, ForeignKey("versions.id", ondelete="SET NULL"), nullable=True)
    invite_code = Column(String(20), unique=True, nullable=True, index=True)  # 项目码，用于成员加入
    original_filename = Column(String(255), nullable=True)  # 上传底板时的原始文件名
    member_permissions = Column(Text, default="[]")  # 开放给成员的权限 JSON 数组
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    # relationships
    owner = relationship("User", back_populates="owned_projects", foreign_keys=[owner_id])
    current_version = relationship("Version", foreign_keys=[current_version_id])
    members = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    versions = relationship("Version", back_populates="project", foreign_keys="Version.project_id", cascade="all, delete-orphan")


class ProjectMember(Base):
    __tablename__ = "project_members"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), default="member")  # owner / member
    joined_at = Column(DateTime, default=utc_now)

    # relationships
    project = relationship("Project", back_populates="members")
    user = relationship("User", back_populates="memberships")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    assigned_to = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    is_public = Column(Boolean, default=False)  # 公开任务：不指定具体人，谁都可以做
    title = Column(String(200), nullable=False)
    page_numbers = Column(String(100), nullable=False)  # e.g. "3" or "3-5"
    edit_type = Column(String(20), nullable=False)  # edit / insert
    insert_position = Column(Integer, nullable=True)  # insert 类型时的位置
    instructions = Column(Text, default="")
    status = Column(String(20), default="pending")  # pending / in_progress / submitted / merged
    submitted_file_path = Column(String(255), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    # relationships
    project = relationship("Project", back_populates="tasks")
    assignee = relationship("User", back_populates="assigned_tasks", foreign_keys=[assigned_to])
    creator = relationship("User", back_populates="created_tasks", foreign_keys=[created_by])
    submissions = relationship("Submission", back_populates="task", cascade="all, delete-orphan")
    downloads = relationship("TaskDownload", back_populates="task", cascade="all, delete-orphan")


class Version(Base):
    __tablename__ = "versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False)
    description = Column(Text, default="")
    file_path = Column(String(255), nullable=False)
    merged_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_current = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utc_now)

    # relationships
    project = relationship("Project", back_populates="versions", foreign_keys=[project_id])
    merger = relationship("User")


class Submission(Base):
    """任务的提交记录（每次提交保存新文件，不覆盖旧提交）"""
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String(255), nullable=False)
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utc_now)

    # relationships
    task = relationship("Task", back_populates="submissions")
    uploader = relationship("User")


class TaskDownload(Base):
    """公开任务的文件下载记录（记录谁下载过这个公开任务的文件）"""
    __tablename__ = "task_downloads"
    __table_args__ = (UniqueConstraint("task_id", "user_id", name="uq_task_download"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    downloaded_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    # relationships
    task = relationship("Task", back_populates="downloads")
    user = relationship("User")
