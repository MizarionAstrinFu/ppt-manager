"""Isolated API tests. No production database, SMTP server or user slides are used."""
import os
import secrets
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches

_sandbox = tempfile.TemporaryDirectory(prefix="ppt-manager-tests-")
_root = Path(_sandbox.name)
os.environ.update(
    DATABASE_URL=f"sqlite:///{(_root / 'test.db').as_posix()}",
    UPLOAD_DIR=str(_root / "uploads"),
    SECRET_KEY=secrets.token_urlsafe(48),
    SMTP_USER="", SMTP_FROM="", SMTP_PASSWORD="", MAX_UPLOAD_SIZE_MB="3",
)

from app import create_user
from app.auth.router import create_access_token, hash_password
from app.database import SessionLocal, engine
from app.files.powerpoint import open_copy
from app.main import app
from app.merges.background import restore_slide_backgrounds
from app.models import Project, User, Version


def tearDownModule():
    engine.dispose()
    _sandbox.cleanup()


def deck(*titles, color=None):
    doc = Presentation()
    for title in titles:
        slide = doc.slides.add_slide(doc.slide_layouts[6])
        box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1))
        box.text = title
        if color:
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor.from_string(color)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()


def titles(content):
    return [slide.shapes[0].text for slide in Presentation(BytesIO(content)).slides]


def auth(user_id):
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.original = deck("A", "B", "C")
        with SessionLocal() as db:
            password_hash = hash_password(secrets.token_urlsafe(16))
            owner = User(username="Owner", email="owner@example.com", password_hash=password_hash)
            member = User(username="Member", email="member@example.com", password_hash=password_hash)
            db.add_all([owner, member])
            db.commit()
            cls.owner_id = owner.id
            cls.member_id = member.id
            cls.owner = auth(owner.id)
            cls.member = auth(member.id)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def setUp(self):
        result = self.client.post("/api/projects", headers=self.owner, data={"name": "季度报告"},
                                  files={"file": ("季度报告.pptx", self.original)})
        self.assertEqual(result.status_code, 201, result.text)
        self.project = result.json()
        self.url = f"/api/projects/{self.project['id']}"

    def task(self, pages="1,3", position=None, user=None):
        request = {"title": "修改", "assigned_to": user or self.owner_id, "page_numbers": pages,
                   "edit_type": "edit" if position is None else "insert", "insert_position": position}
        result = self.client.post(self.url + "/tasks", headers=self.owner, json=request)
        self.assertEqual(result.status_code, 201, result.text)
        return result.json()["id"]

    def submit(self, task, data, status=200):
        result = self.client.put(f"/api/tasks/{task}/submit", headers=self.owner,
                                 files={"file": ("slides.pptx", data)})
        self.assertEqual(result.status_code, status, result.text)

    def merge(self, tasks, selected=None, status=200):
        response = self.client.post(self.url + "/merge", headers=self.owner,
                                    json={"task_ids": tasks, "submission_ids": selected or {}})
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def test_local_account(self):
        password = secrets.token_urlsafe(16)
        with patch("builtins.input", side_effect=["Local", "local@example.com"]), \
                patch.object(create_user, "getpass", return_value=password):
            create_user.main()
        response = self.client.post("/api/auth/login", json={"email": "local@example.com", "password": password})
        self.assertEqual(response.status_code, 200)

    def test_email_registration_and_reset(self):
        email = "signup@example.com"
        password = secrets.token_urlsafe(12)
        with patch("app.auth.router._send_verification_email") as mail:
            self.assertEqual(self.client.post("/api/auth/send-code", json={"email": email}).status_code, 200)
            code = mail.call_args.args[1]
            data = {"email": email, "username": "New", "code": code, "password": password}
            self.assertEqual(self.client.post("/api/auth/register", json=data).status_code, 201)
            reset = {"email": email, "code": code, "new_password": secrets.token_urlsafe(12)}
            self.assertEqual(self.client.post("/api/auth/reset-password", json=reset).status_code, 400)
            self.assertEqual(self.client.post("/api/auth/send-code", json={"email": email}).status_code, 200)
            reset["code"] = mail.call_args.args[1]
            self.assertEqual(self.client.post("/api/auth/reset-password", json=reset).status_code, 200)
            login = {"email": email, "password": reset["new_password"]}
            self.assertEqual(self.client.post("/api/auth/login", json=login).status_code, 200)

    def test_removed_member(self):
        invitation = {"invite_code": self.project["invite_code"]}
        join = self.client.post("/api/projects/join", json=invitation, headers=self.member)
        self.assertEqual(join.status_code, 200)
        task = self.task(user=self.member_id)
        mine = lambda: [t["id"] for t in self.client.get("/api/tasks/my", headers=self.member).json()]
        self.assertIn(task, mine())
        self.assertEqual(self.client.delete(self.url + f"/members/{self.member_id}", headers=self.owner).status_code, 204)
        self.assertNotIn(task, mine())
        self.assertEqual(self.client.post("/api/projects/join", json=invitation, headers=self.member).status_code, 404)
        for endpoint in ("/versions", "/tasks", "/base/download", "/preview.pdf", "/members", "/slide-titles"):
            self.assertEqual(self.client.get(self.url + endpoint, headers=self.member).status_code, 403)
        self.assertEqual(self.client.get(f"/api/tasks/{task}/download-page", headers=self.member).status_code, 403)

    def test_invalid_uploads_and_pages(self):
        for data, status in [(b"broken", 400), (deck(), 400), (bytes(4 * 1024 * 1024), 413)]:
            result = self.client.post("/api/projects", headers=self.owner, data={"name": "错误底稿"},
                                      files={"file": ("bad.pptx", data)})
            self.assertEqual(result.status_code, status)
        invalid = {"title": "修改", "assigned_to": self.owner_id, "edit_type": "edit"}
        for pages in ("0", "3-1", "1,4", "x"):
            result = self.client.post(self.url + "/tasks", headers=self.owner, json={**invalid, "page_numbers": pages})
            self.assertEqual(result.status_code, 400)
        task = self.task()
        self.submit(task, deck("A"), status=400)
        self.submit(task, b"broken", status=400)
        self.submit(task, deck("new A", "new C"))

    def test_merge_selection_and_rollback(self):
        task = self.task()
        self.submit(task, deck("first A", "first C"))
        first = self.client.get(f"/api/tasks/{task}/submissions", headers=self.owner).json()[0]["id"]
        self.submit(task, deck("latest A", "latest C"))
        insert = self.task(position=2)
        self.submit(insert, deck("X", "Y"))
        payload = {str(task): first}
        self.merge([task, insert], {str(insert): first}, 400)
        self.merge([task, 999999], payload, 400)
        self.merge([task, task], payload, 400)

        def render(working, total, edits, inserts):
            self.assertEqual(total, 3)
            self.assertEqual(titles(Path(edits[1][0]).read_bytes()), ["first A", "first C"])
            self.assertEqual(edits[3][1], 2)
            self.assertEqual((inserts[0][0], inserts[0][3]), (2, 2))
            working.write_bytes(deck("first A", "B", "X", "Y", "first C"))

        with patch("app.merges.service._render", side_effect=render):
            result = self.merge([task, insert], payload)
        self.assertNotIn("file_path", result)
        self.assertEqual(result["version_number"], 2)
        self.assertEqual(titles(self.client.get(self.url + "/base/download", headers=self.owner).content),
                         ["first A", "B", "X", "Y", "first C"])
        self.rollback()

    def rollback(self):
        response = self.client.post(self.url + "/rollback", headers=self.owner,
                                    json={"version_id": self.project["current_version_id"]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.get(self.url + "/base/download", headers=self.owner).content, self.original)
        history = self.client.get(self.url + "/versions", headers=self.owner).json()
        self.assertEqual([v["version_number"] for v in history if v["is_current"]], [1])

    def test_failed_commit_preserves_base(self):
        from app.versions.service import activate_version
        with SessionLocal() as db:
            project = db.get(Project, self.project["id"])
            source = _root / "candidate.pptx"
            source.write_bytes(deck("replacement"))
            version = Version(project_id=project.id, version_number=2, file_path=str(source), is_current=False)
            db.add(version)
            with patch.object(db, "commit", side_effect=RuntimeError("write failed")), self.assertRaises(RuntimeError):
                activate_version(db, project, version)
        self.assertEqual(self.client.get(self.url + "/base/download", headers=self.owner).content, self.original)
        self.assertEqual(len(self.client.get(self.url + "/versions", headers=self.owner).json()), 1)

    def test_overlap_is_reported(self):
        tasks = [self.task("2"), self.task("2")]
        for task in tasks:
            self.submit(task, deck("B"))
        self.merge(tasks, status=400)
        self.assertEqual(self.client.get(self.url + "/base/download", headers=self.owner).content, self.original)

    def test_powerpoint_instance_lifecycle(self):
        import pythoncom
        import win32com.client
        from pywintypes import com_error

        existing_app = MagicMock()
        existing_document = MagicMock()
        existing_app.Presentations.Open.return_value = existing_document

        with patch.object(pythoncom, "CoInitialize"), patch.object(pythoncom, "CoUninitialize"), \
                patch.object(win32com.client, "GetActiveObject", return_value=existing_app), \
                patch.object(win32com.client, "DispatchEx") as dispatch_ex:
            with open_copy(_root / "existing.pptx") as document:
                self.assertIs(document, existing_document)
            existing_document.Close.assert_called_once_with()
            existing_app.Quit.assert_not_called()
            dispatch_ex.assert_not_called()

        owned_app = MagicMock()
        owned_document = MagicMock()
        owned_app.Presentations.Open.return_value = owned_document
        no_running_server = com_error(-1, "No active server", None, None)

        with patch.object(pythoncom, "CoInitialize"), patch.object(pythoncom, "CoUninitialize"), \
                patch.object(win32com.client, "GetActiveObject", side_effect=no_running_server), \
                patch.object(win32com.client, "DispatchEx", return_value=owned_app) as dispatch_ex:
            with open_copy(_root / "owned.pptx") as document:
                self.assertIs(document, owned_document)
            dispatch_ex.assert_called_once_with("PowerPoint.Application")
            owned_document.Close.assert_called_once_with()
            owned_app.Quit.assert_called_once_with()

    def test_background_restoration(self):
        path = _root / "destination.pptx"
        source = _root / "source.pptx"
        path.write_bytes(self.original)
        source.write_bytes(deck("new", color="225588"))
        restore_slide_backgrounds(str(path), [(2, str(source), 1)])
        slides = Presentation(str(path)).slides
        self.assertEqual(str(slides[1].background.fill.fore_color.rgb), "225588")

    @unittest.skipUnless(os.getenv("PPT_MANAGER_TEST_OFFICE") == "1", "requires desktop PowerPoint")
    def test_powerpoint(self):
        edit = self.task()
        insert = self.task(position=2)
        pages = self.client.get(f"/api/tasks/{edit}/download-page", headers=self.owner)
        self.assertEqual(pages.status_code, 200, pages.status_code)
        self.assertEqual(titles(pages.content), ["A", "C"])
        context = self.client.get(f"/api/tasks/{insert}/download-context", headers=self.owner)
        self.assertEqual(titles(context.content), ["B", "C"])
        self.submit(edit, deck("first A", "first C", color="225588"))
        first = self.client.get(f"/api/tasks/{edit}/submissions", headers=self.owner).json()[0]["id"]
        self.submit(edit, deck("latest A", "latest C"))
        self.submit(insert, deck("X", "Y", color="88AA11"))
        self.merge([edit, insert], {str(edit): first})
        content = self.client.get(self.url + "/base/download", headers=self.owner).content
        self.assertEqual(titles(content), ["first A", "B", "X", "Y", "first C"])
        slides = Presentation(BytesIO(content)).slides
        self.assertEqual(str(slides[4].background.fill.fore_color.rgb), "225588")
        self.assertEqual(str(slides[2].background.fill.fore_color.rgb), "88AA11")
        pdf = self.client.get(self.url + "/preview.pdf", headers=self.owner)
        self.assertTrue(pdf.content.startswith(b"%PDF"), pdf.status_code)
        self.rollback()
