from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import settings
from app.database import engine, Base

# 先导入所有模型，确保 Base.metadata 知道所有表
import app.models  # noqa: F401

# 创建所有数据库表
Base.metadata.create_all(bind=engine)

# ===== 轻量数据库迁移 =====
from sqlalchemy import text, inspect
from app.database import SessionLocal


def _migrate():
    """为旧数据库增量添加缺失的列"""
    inspector = inspect(engine)
    if "projects" in inspector.get_table_names():
        existing_cols = {c["name"] for c in inspector.get_columns("projects")}
        if "invite_code" not in existing_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE projects ADD COLUMN invite_code VARCHAR(20)"))
        if "original_filename" not in existing_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE projects ADD COLUMN original_filename VARCHAR(255)"))
        if "member_permissions" not in existing_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE projects ADD COLUMN member_permissions TEXT DEFAULT '[]'"))

        # 在补齐所有旧字段之后再读取 ORM 对象。
        from app.models import Project
        from app.projects.service import generate_invite_code
        with SessionLocal() as db:
            for project in db.query(Project).filter(Project.invite_code.is_(None)).all():
                project.invite_code = generate_invite_code(db)
                db.flush()
            db.commit()

    # 任务表：补 is_public 列（公开任务）
    if "tasks" in inspector.get_table_names():
        task_cols = {c["name"] for c in inspector.get_columns("tasks")}
        if "is_public" not in task_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE tasks ADD COLUMN is_public BOOLEAN DEFAULT 0"))

    # 为已有的 submitted 任务回填 Submission 记录（幂等）
    if "submissions" in inspector.get_table_names():
        from app.models import Task, Submission
        db = SessionLocal()
        try:
            for task in db.query(Task).filter(Task.status == "submitted", Task.submitted_file_path != None).all():
                exists = db.query(Submission).filter(Submission.task_id == task.id).first()
                if not exists:
                    db.add(Submission(task_id=task.id, file_path=task.submitted_file_path, uploaded_by=task.assigned_to))
            db.commit()
        finally:
            db.close()


_migrate()

app = FastAPI(
    title="PPT 协作管理器",
    description="团队 PowerPoint 页面协作、提交合并与版本管理",
    version="1.0.0",
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 确保上传目录存在
settings.upload_path.mkdir(parents=True, exist_ok=True)

# 注册路由
from app.auth.router import router as auth_router
from app.projects.router import router as projects_router
from app.tasks.router import router as tasks_router
from app.merges.router import router as merges_router
from app.versions.router import router as versions_router

app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(tasks_router)
app.include_router(merges_router)
app.include_router(versions_router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "message": "PPT 协作管理器运行中"}


# 后端托管前端构建产物
# 前端构建后位于 ../frontend/dist，后端直接提供网页。
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

if FRONTEND_DIST.exists():
    # 挂载静态资源（js/css/图片等）
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        """SPA 回退：所有非 API 的 GET 请求返回 index.html"""
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "接口不存在"})
        # 如果是存在的静态文件，直接返回
        try:
            candidate = (FRONTEND_DIST / full_path).resolve()
            candidate.relative_to(FRONTEND_DIST.resolve())
        except (OSError, ValueError, RuntimeError):
            candidate = None
        if candidate is not None and full_path and candidate.is_file():
            return FileResponse(str(candidate))
        # 否则返回 index.html，交给前端路由处理
        index = FRONTEND_DIST / "index.html"
        if index.exists():
            return FileResponse(str(index))
        return JSONResponse(status_code=404, content={"detail": "前端未构建，请先运行 npm run build"})
