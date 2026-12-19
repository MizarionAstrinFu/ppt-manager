# 页序 · PPT 协作管理器

把演示文稿中的工作拆分到具体页面，收集团队提交的修改，合并为新版本，并保留可回退的版本历史。

**此项目面向 Windows 桌面使用。** 页面提取、合并和 PDF 预览通过 Microsoft PowerPoint 自动化完成，运行电脑需要安装 PowerPoint。

## 功能

- 邮箱验证码注册、密码重置和登录
- 创建团队项目，上传 PowerPoint 模板
- 使用项目码加入团队
- 按页面或页面范围分配编辑、插页任务
- 下载任务所需页面或插页参考页面
- 收集成员提交，保存每次提交记录
- 合并修改并保留每一版演示文稿
- 查看 PDF 预览，回退到以前的版本
- 项目负责人可配置成员权限

## 快速开始

需要 Windows 10 或 11、Python 3.10 至 3.12，以及已安装的 Microsoft PowerPoint。Vite 需要 Node.js 20.19 以上的 20.x，或 22.12 及更新版本。首次启动需要联网下载 Python 和 Node.js 依赖。

下载 [源代码](https://github.com/MizarionAstrinFu/ppt-manager/archive/refs/heads/main.zip) 并解压，或在终端运行以下命令。

```powershell
git clone https://github.com/MizarionAstrinFu/ppt-manager.git
cd ppt-manager
.\start.bat
```

如果下载的是压缩包，双击根目录里的 `start.bat`。等待首次依赖安装和网页构建完成，保持服务窗口打开，在浏览器中打开 [http://127.0.0.1:9000](http://127.0.0.1:9000)。

**没有邮件服务器也可以试用。** 首次启动后，在项目根目录另开一个 PowerShell 窗口，按以下步骤在本机创建账号。按提示输入用户名、邮箱和密码，回到网页用邮箱和密码登录。此命令只在本机终端运行。

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.create_user
```

## 完成一次协作

1. 创建项目并上传一份 `.pptx` 底稿，系统会保留初始版本 v1。
2. 邀请成员或把项目码分享给团队。移除成员时项目码自动更新。
3. 点击「分配任务」并选择负责人和页码。单人试用时可以分配给自己。
4. 从「我的任务」下载分配页。按页码从小到大的顺序提交修改页，编辑任务的页数需与分配页数相同。插页任务只提交新页，位置 0 表示文稿开头。
5. 在项目详情中选择某次提交进行合并，或批量合并各任务的最新提交。多个任务同时修改同一页时，先确定要采用哪份提交。可在「版本历史」下载或回退，已归档的版本会保留。

插页或回退后，底稿页码可能改变。继续处理尚未合并的任务前，请先预览并核对页码。

## 团队访问

服务器默认只监听本机地址，以免首次运行时把文件和登录信息暴露到网络。团队成员需要远程访问时，请将服务部署在受信任的网络中并配置 HTTPS 和防火墙规则。不要直接把此开发版服务暴露在公网。

如需通过反向代理或网络隧道进行远程协作，将代理目标指向运行电脑的 `127.0.0.1:9000`。代理必须使用 HTTPS，并且只能开放给获准的团队成员。远程连接会访问此电脑中的项目文件，电脑关机时服务也会停止。

## 邮箱验证码配置

网页自助注册和密码重置需要 SMTP。首次启动会在 `backend/.env` 中保存随机 `SECRET_KEY`。若文件已存在，请保留原密钥并补充邮件设置。若还没有该文件，可先复制 `backend/.env.example` 并将副本命名为 `backend/.env`。更改后重启后端。

```dotenv
SMTP_HOST=smtp.example.com
SMTP_PORT=465
SMTP_USER=your-address@example.com
SMTP_PASSWORD=your-smtp-app-password
SMTP_FROM=
```

`SMTP_FROM` 留空时会使用 `SMTP_USER`。程序使用 SMTP over SSL，请使用服务商提供的 SSL 端口。不要把 `.env`、邮件密码、数据库或演示文稿提交到 Git。

## 日常开发

后端开发服务使用 Python 环境，网页开发服务由 Vite 提供，并将 API 请求代理到本机后端。

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 9000
```

在另一个 PowerShell 窗口中启动前端。

```powershell
cd frontend
npm ci
npm run dev
```

开发页面默认位于 [http://localhost:5173](http://localhost:5173)。运行后端后，可以在 [http://127.0.0.1:9000/docs](http://127.0.0.1:9000/docs) 查看 API 文档。

生产网页文件可使用 `npm run build` 生成。然后从 `backend` 目录启动后端，后端会提供 `frontend/dist` 中的网页。

## 项目数据与备份

SQLite 数据库和上传文件只储存在运行电脑上。默认位置为 `backend/ppt_manager.db` 和 `backend/uploads/`。将这两个位置定期备份到安全的存储空间，并在更新前先备份。

仓库忽略环境文件、数据库、上传文件、构建输出、依赖目录和本地开发配置。代码中使用的 SMTP 凭据和团队数据不得放入公开仓库。

## 技术栈

- 后端使用 FastAPI、SQLAlchemy、SQLite 和 PyWin32
- 前端使用 Vue 3、TypeScript、Vite 和 Element Plus
- PowerPoint 页面处理和 PDF 预览依赖本机 Microsoft PowerPoint

## 测试与贡献

[贡献指南](CONTRIBUTING.md) 包含隔离测试和本机 PowerPoint 集成测试步骤。欢迎提交可复现的问题和改进建议。报告涉及隐私的问题时请参考[安全说明](SECURITY.md)。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。
