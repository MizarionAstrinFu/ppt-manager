"""Create an account from a trusted local terminal without configuring SMTP."""
from getpass import getpass

from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.auth.router import check_password_length, hash_password
from app.database import Base, SessionLocal, engine
from app.models import User


def main() -> None:
    name = input("用户名：").strip()
    if not 1 <= len(name) <= 50:
        raise SystemExit("用户名应为 1 到 50 个字符。")
    try:
        email = validate_email(input("邮箱：").strip(), check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise SystemExit("请输入有效邮箱。") from exc
    password = getpass("密码（至少 6 个字符）：")
    try:
        check_password_length(password)
    except HTTPException as exc:
        raise SystemExit(exc.detail) from exc
    if password != getpass("再次输入密码："):
        raise SystemExit("两次输入的密码不一致。")

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add(User(username=name, email=email, password_hash=hash_password(password)))
        try:
            db.commit()
        except IntegrityError as exc:
            raise SystemExit("用户名或邮箱已存在，请使用其他账号信息。") from exc
    print("账号已创建，请在登录页使用邮箱和密码登录。")


if __name__ == "__main__":
    main()
