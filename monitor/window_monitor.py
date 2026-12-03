from __future__ import annotations
from typing import Optional
import psutil
import win32gui
import win32process


def get_active_window_info() -> tuple[Optional[str], Optional[str], Optional[int]]:
    try:
        hwnd = win32gui.GetForegroundWindow()
    except Exception:
        return None, None, None

    if not hwnd:
        return None, None, None

    try:
        title = win32gui.GetWindowText(hwnd)
    except Exception:
        title = ""

    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
    except Exception:
        return None, title, None

    try:
        proc = psutil.Process(pid)
        exe = proc.exe()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
        return None, title, pid

    return exe, title, pid