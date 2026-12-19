"""Manage a request-owned PowerPoint instance without closing the user's Office session."""
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

from fastapi import HTTPException

# PowerPoint uses a desktop COM server shared by interactive and background requests.
office_lock = RLock()


@contextmanager
def open_copy(path: Path):
    """Open a private working copy and close only the application created here."""
    try:
        import pythoncom
        import win32com.client
        from pywintypes import com_error
    except ImportError as exc:
        raise HTTPException(503, "此操作需要 Windows 和 Microsoft PowerPoint") from exc

    with office_lock:
        pythoncom.CoInitialize()
        app = None
        created_application = False
        try:
            try:
                app = win32com.client.GetActiveObject("PowerPoint.Application")
            except com_error:
                app = win32com.client.DispatchEx("PowerPoint.Application")
                created_application = True

            presentation = app.Presentations.Open(str(path.resolve()), WithWindow=False)
            try:
                yield presentation
            finally:
                # Discard unsaved changes on failure, then close only our document.
                try:
                    presentation.Saved = True
                finally:
                    presentation.Close()
        except com_error as exc:
            raise HTTPException(503, "PowerPoint 处理失败，请检查本机 Office 和演示文稿") from exc
        finally:
            try:
                if created_application and app is not None:
                    app.Quit()
            except com_error:
                pass
            finally:
                pythoncom.CoUninitialize()
