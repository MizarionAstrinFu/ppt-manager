import secrets
import smtplib
import ssl
from collections import defaultdict
from email.header import Header
from email.mime.text import MIMEText
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import bcrypt
from jose import jwt
from datetime import datetime, timedelta, timezone
from app.timestamps import utc_now

from app.config import settings
from app.database import get_db
from app.models import User, Project, ProjectMember, Task
from app.schemas import UserRegister, UserLogin, Token, SendCodeRequest, ResetPassword, UserOut
from app.auth.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["认证"])

# ===== 邮箱验证码（内存存储，短效）=====
_verification_codes = {}  # {email: {"code", "expires_at", "sent_at", "attempts"}}
_CODE_TTL_SECONDS = 300  # 验证码 5 分钟有效
_CODE_SEND_INTERVAL = 60  # 同一邮箱 60 秒内只能发一次
_CODE_MAX_ATTEMPTS = 5  # 验证码最多尝试次数


def _send_verification_email(to_email: str, code: str):
    """用 SMTP 发送验证码邮件"""
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        raise HTTPException(status_code=500, detail="邮件服务未配置，请联系管理员")

    from_addr = settings.SMTP_FROM or settings.SMTP_USER
    msg = MIMEText(f"你的验证码是：{code}，{_CODE_TTL_SECONDS // 60} 分钟内有效。若非本人操作请忽略。", "plain", "utf-8")
    msg["Subject"] = Header("PPT 协作管理器 - 验证码", "utf-8")
    msg["From"] = from_addr
    msg["To"] = to_email

    try:
        with smtplib.SMTP_SSL(
            settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=ssl.create_default_context()
        ) as server:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(from_addr, [to_email], msg.as_string())
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(503, "验证码发送失败，请检查邮件服务设置") from exc


def _verify_code(email: str, code: str):
    """校验邮箱验证码，通过后删除记录；失败则抛异常"""
    record = _verification_codes.get(email)
    if not record or utc_now() > record["expires_at"]:
        raise HTTPException(status_code=400, detail="验证码无效或已过期，请重新获取")
    if record["attempts"] >= _CODE_MAX_ATTEMPTS:
        raise HTTPException(status_code=400, detail="验证码错误次数过多，请重新获取")
    if record["code"] != code.strip():
        record["attempts"] += 1
        raise HTTPException(status_code=400, detail="验证码错误")
    _verification_codes.pop(email, None)

# ===== 登录限流（内存版，防暴力破解）=====
_login_attempts = defaultdict(list)
_MAX_ATTEMPTS = 5
_WINDOW_MINUTES = 15


def _is_rate_limited(email: str) -> bool:
    now = utc_now()
    attempts = [t for t in _login_attempts[email] if (now - t).total_seconds() < _WINDOW_MINUTES * 60]
    _login_attempts[email] = attempts
    return len(attempts) >= _MAX_ATTEMPTS


def _record_failed(email: str):
    _login_attempts[email].append(utc_now())


def _clear_attempts(email: str):
    _login_attempts.pop(email, None)


def check_password_length(password: str):
    if len(password) < 6 or len(password.encode("utf-8")) > 72:
        raise HTTPException(400, "密码至少 6 个字符，UTF-8 编码后最多 72 字节")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(body: UserRegister, db: Session = Depends(get_db)):
    check_password_length(body.password)
    body.username = body.username.strip()
    if not 1 <= len(body.username) <= 50:
        raise HTTPException(400, "用户名应为 1 到 50 个字符")
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    # 校验邮箱验证码
    _verify_code(body.email, body.code)

    user = User(
        username=body.username,
        email=body.email,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/reset-password")
def reset_password(body: ResetPassword, db: Session = Depends(get_db)):
    """忘记密码：验证验证码后重置密码"""
    check_password_length(body.new_password)
    # 校验验证码
    _verify_code(body.email, body.code)

    # 校验用户存在
    user = db.query(User).filter(User.email == body.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="该邮箱尚未注册")

    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"message": "密码已重置，请用新密码登录"}


@router.post("/send-code")
def send_code(body: SendCodeRequest):
    """发送邮箱验证码"""
    email = body.email.strip()

    # 发送限流：同一邮箱 60 秒内只能发一次
    now = utc_now()
    existing = _verification_codes.get(email)
    if existing and (now - existing["sent_at"]).total_seconds() < _CODE_SEND_INTERVAL:
        wait = int(_CODE_SEND_INTERVAL - (now - existing["sent_at"]).total_seconds())
        raise HTTPException(status_code=429, detail=f"发送过于频繁，请 {wait} 秒后再试")

    code = f"{secrets.randbelow(1_000_000):06d}"
    _verification_codes[email] = {
        "code": code,
        "expires_at": now + timedelta(seconds=_CODE_TTL_SECONDS),
        "sent_at": now,
        "attempts": 0,
    }

    try:
        _send_verification_email(email, code)
    except Exception:
        _verification_codes.pop(email, None)
        raise
    return {"message": "验证码已发送，请查收邮件"}


@router.post("/login", response_model=Token)
def login(body: UserLogin, db: Session = Depends(get_db)):
    # 限流检查
    if _is_rate_limited(body.email):
        raise HTTPException(
            status_code=429,
            detail=f"登录失败次数过多，请 {_WINDOW_MINUTES} 分钟后再试",
        )

    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        _record_failed(body.email)
        raise HTTPException(status_code=401, detail="邮箱或密码错误")

    _clear_attempts(body.email)
    token = create_access_token({"sub": str(user.id)})
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """注销账号：删除账号及其成员关系、任务。若名下有项目则拒绝。"""
    # 检查是否是任何项目的负责人
    owned_projects = db.query(Project).filter(Project.owner_id == current_user.id).all()
    if owned_projects:
        names = "、".join(p.name for p in owned_projects[:3])
        raise HTTPException(
            status_code=400,
            detail=f"你是 {len(owned_projects)} 个项目的负责人（如：{names}），请先删除或转移这些项目再注销",
        )

    # 删除成员关系
    db.query(ProjectMember).filter(ProjectMember.user_id == current_user.id).delete()
    # 删除分配给该用户的任务
    db.query(Task).filter(Task.assigned_to == current_user.id).delete()
    # 删除该用户创建的任务
    db.query(Task).filter(Task.created_by == current_user.id).delete()
    # 删除用户（版本的 merged_by 外键为 SET NULL，不受影响）
    db.delete(current_user)
    db.commit()
