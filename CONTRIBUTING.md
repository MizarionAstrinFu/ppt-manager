# 贡献指南

欢迎提交问题反馈和改进建议。请用简洁的步骤描述问题，并说明 Python、Node.js 和 Windows 的版本。

提交问题时，请勿附带 SMTP 密码、访问令牌、用户数据库、客户演示文稿或包含个人信息的截图。

## 本地检查

在项目根目录打开 PowerShell。后端测试会生成独立的临时数据库和演示文稿，使用模拟发信服务。常规测试不启动 Office。

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

如需验证真实的页面提取、历史提交选择、插页、背景、PDF 转换和回退，请在已安装 Microsoft PowerPoint 的 Windows 桌面环境中继续运行以下命令。

```powershell
$env:PPT_MANAGER_TEST_OFFICE = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:PPT_MANAGER_TEST_OFFICE
```

在项目根目录另开终端编译前端。

```powershell
cd frontend
npm ci
npm run build
```

## 提交更改

- 让一个改动聚焦于一项明确的改进。
- 保持 Python、Vue 和 TypeScript 代码的现有格式。
- 在提交说明中写清楚改动影响的用户操作。
- 不提交环境文件、数据库、上传文件或构建产物。
