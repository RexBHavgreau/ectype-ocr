"""Sending a file to the Recycle Bin, so a PDF replaced by its OCR'd copy can be had back
(`--replace`, batch.py and `ectype run`).

On Windows: the shell's own delete with undo (SHFileOperationW, FOF_ALLOWUNDO), silent, except
that Windows asks first when it can't recycle the file and would delete it for good (a network
drive has no Recycle Bin; a file larger than the bin): FOF_WANTNUKEWARNING. Answered No, nothing
is deleted and `NotRecycled` is raised. Elsewhere (Ectype is a Windows program; this is for its
tests): the freedesktop.org trash in the user's data folder.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote


class NotRecycled(OSError):
    """The file couldn't be put in the Recycle Bin; it is where it was."""


def to_recycle_bin(path: Path) -> None:
    path = Path(path).resolve()
    if not path.is_file():
        raise NotRecycled(f"{path} isn't there")
    if sys.platform == "win32":
        _windows(path)
    else:
        _freedesktop(path)
    if path.exists():
        raise NotRecycled(f"{path} is still there (open in another program?)")


def _windows(path: Path) -> None:
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE = 3
    flags = 0x0040 | 0x0010 | 0x0004 | 0x0400 | 0x4000  # ALLOWUNDO, NOCONFIRMATION, SILENT, NOERRORUI, WANTNUKEWARNING
    op = SHFILEOPSTRUCTW(None, FO_DELETE, str(path) + "\0", None, flags, False, None, None)  # pFrom ends in two NULs
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code != 0 or op.fAnyOperationsAborted:
        raise NotRecycled(f"Windows couldn't put {path.name} in the Recycle Bin (code {code})")


def _freedesktop(path: Path) -> None:
    home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "Trash"
    files, info = home / "files", home / "info"
    files.mkdir(parents=True, exist_ok=True)
    info.mkdir(parents=True, exist_ok=True)
    name, n = path.name, 1
    while (files / name).exists() or (info / f"{name}.trashinfo").exists():
        n += 1
        name = f"{path.stem} ({n}){path.suffix}"
    (info / f"{name}.trashinfo").write_text(
        f"[Trash Info]\nPath={quote(str(path))}\nDeletionDate={datetime.now():%Y-%m-%dT%H:%M:%S}\n", encoding="utf-8")
    try:
        os.replace(path, files / name)
    except OSError:
        import shutil

        try:
            shutil.move(str(path), files / name)  # another drive
        except OSError as exc:
            (info / f"{name}.trashinfo").unlink(missing_ok=True)
            raise NotRecycled(str(exc)) from exc
