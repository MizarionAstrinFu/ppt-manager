import secrets
from pathlib import Path
from pydantic_settings import BaseSettings

_DEFAULT_SECRET = "change-this-to-a-random-secret-key-in-production"


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./ppt_manager.db"
    SECRET_KEY: str = _DEFAULT_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 2048  # 上传大小上限（MB），默认 2GB，防超大文件攻击
    FRONTEND_URL: str = "http://localhost:5173"
    # 邮件验证码 SMTP 配置
    SMTP_HOST: str = "smtp.163.com"
    SMTP_PORT: int = 465
    SMTP_USER: str = ""  # 发信账号
    SMTP_PASSWORD: str = ""  # SMTP 授权码
    SMTP_FROM: str = ""  # 发件人，默认用 SMTP_USER

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def upload_path(self) -> Path:
        return Path(self.UPLOAD_DIR)


settings = Settings()

# 安全加固：如果 SECRET_KEY 还是默认占位符，生成一个随机 key 并持久化到 .env，
# 避免使用公开的默认密钥导致 JWT 可被伪造。
if not settings.SECRET_KEY.strip() or settings.SECRET_KEY == _DEFAULT_SECRET:
    generated = secrets.token_urlsafe(48)
    settings.SECRET_KEY = generated

    env_file = Path(".env")
    try:
        if env_file.exists():
            lines = env_file.read_text(encoding="utf-8").splitlines()
            new_lines = []
            found = False
            for line in lines:
                if line.startswith("SECRET_KEY="):
                    new_lines.append(f"SECRET_KEY={generated}")
                    found = True
                else:
                    new_lines.append(line)
            if not found:
                new_lines.append(f"SECRET_KEY={generated}")
            env_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        else:
            env_file.write_text(f"SECRET_KEY={generated}\n", encoding="utf-8")
    except OSError:
        # 写回失败也不影响运行，只是重启后 key 会重新生成（已有 token 失效）
        pass
