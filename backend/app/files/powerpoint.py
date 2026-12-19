"""Manage only the temporary document owned by this request."""
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

from fastapi import HTTPException

# Desktop PowerPoint may share a single process between automation clients.
office_lock = RLock()


@contextmanager
def open_copy(path: Path):
    """Open an isolated working copy and leave other PowerPoint windows alone."""
    try:
        import pythoncom
        import win32com.client
        from pywintypes import com_error
    except ImportError as exc:
        raise HTTPException(503, "此操作需要 Windows 和 Microsoft PowerPoint") from exc

    with office_lock:
        pythoncom.CoInitialize()
        try:
            app = win32com.client.Dispatch("PowerPoint.Application")
            presentation = app.Presentations.Open(str(path.resolve()), WithWindow=False)
            try:
                yield presentation
            finally:
                # Discard outstanding edits on failure. Never quit a shared application.
                try:
                    presentation.Saved = True
                finally:
                    presentation.Close()
        except com_error as exc:
            raise HTTPException(503, "PowerPoint 处理失败，请检查本机 Office 和演示文稿") from exc
        finally:
            pythoncom.CoUninitialize()
