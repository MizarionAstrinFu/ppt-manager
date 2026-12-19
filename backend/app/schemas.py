from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


# ============ Auth ============
class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    code: str = ""  # 邮箱验证码


class UserLogin(BaseModel):
    email: str
    password: str


class SendCodeRequest(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    email: EmailStr
    code: str
    new_password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ============ Projects ============
class ProjectCreate(BaseModel):
    name: str
    description: str = ""


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    owner_id: int
    current_version_id: Optional[int] = None
    invite_code: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    owner_name: Optional[str] = None

    model_config = {"from_attributes": True}


class MemberAdd(BaseModel):
    username: str


class JoinProject(BaseModel):
    invite_code: str


class MemberOut(BaseModel):
    id: int
    user_id: int
    username: str
    role: str
    joined_at: datetime


# ============ Tasks ============
class TaskCreate(BaseModel):
    assigned_to: Optional[int] = None
    is_public: bool = False  # 公开任务：不指定具体人，谁都可以做
    title: str
    page_numbers: str  # "3" or "3-5"
    edit_type: str  # edit / insert
    insert_position: Optional[int] = None
    instructions: str = ""


class TaskOut(BaseModel):
    id: int
    project_id: int
    assigned_to: Optional[int] = None
    is_public: bool = False
    assignee_name: Optional[str] = None
    title: str
    page_numbers: str
    edit_type: str
    insert_position: Optional[int] = None
    instructions: str
    status: str
    created_by: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ============ Versions ============
class VersionOut(BaseModel):
    id: int
    project_id: int
    version_number: int
    description: str
    merged_by: Optional[int] = None
    merger_name: Optional[str] = None
    is_current: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RollbackRequest(BaseModel):
    version_id: int


# ============ Merge ============
class MergeRequest(BaseModel):
    task_ids: list[int] = Field(min_length=1)
    submission_ids: dict[int, int] = Field(default_factory=dict)  # 缺省用最新提交
    description: str = ""  # 本次合并说明
