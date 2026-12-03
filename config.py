"""JSON-backed configuration. Atomic writes, schema-validated on load."""
from __future__ import annotations

import json
import os
import tempfile
from typing import Any
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
def _config_dir() -> str:
    if getattr(sys, "frozen", False):
        # Running inside PyInstaller .exe → use the folder next to main.exe
        return os.path.dirname(sys.executable)
    return HERE

CONFIG_PATH = os.path.join(_config_dir(), "config.json")

# Hard-coded punishment video — no user selection.
VIDEO_PATH = os.path.join(HERE, "assets", "punishment_videos", "adichi_thooku_saami.mp4")

_SCHEMA: dict[str, Any] = {
    "blocked_apps": [],
    "blocked_sites": [],
}


def load() -> dict[str, Any]:
    if not os.path.exists(CONFIG_PATH):
        data = {k: list(v) for k, v in _SCHEMA.items()}
        save(data)
        return data

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        data = {}

    if not isinstance(data, dict):
        data = {}

    for key, default in _SCHEMA.items():
        if key not in data or not isinstance(data[key], list):
            data[key] = list(default)

    data["blocked_apps"] = [str(p) for p in data["blocked_apps"] if isinstance(p, str)]
    data["blocked_sites"] = [
        str(s).strip().lower() for s in data["blocked_sites"] if isinstance(s, str) and s.strip()
    ]
    return data


def save(data: dict[str, Any]) -> None:
    directory = os.path.dirname(CONFIG_PATH) or "."
    fd, tmp_path = tempfile.mkstemp(prefix=".config-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, CONFIG_PATH)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def video_available() -> bool:
    return os.path.exists(VIDEO_PATH)