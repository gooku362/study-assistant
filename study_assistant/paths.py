from __future__ import annotations

import os
import sys
from pathlib import Path


APP_NAME = "StudyAssistant"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(relative_path: str) -> Path:
    if is_frozen():
        base = Path(getattr(sys, "_MEIPASS", app_dir()))
    else:
        base = app_dir()
    return base / relative_path


def data_dir() -> Path:
    configured = os.environ.get("STUDY_ASSISTANT_DATA_DIR")
    if configured:
        root = Path(configured).expanduser()
    elif is_frozen():
        root = app_dir() / "data"
    else:
        root = app_dir() / "data"
    root.mkdir(parents=True, exist_ok=True)
    return root


def notes_dir() -> Path:
    root = data_dir() / "Notes_Ultimate"
    root.mkdir(parents=True, exist_ok=True)
    return root


def config_path() -> Path:
    return data_dir() / "config.json"


def db_path() -> Path:
    return data_dir() / "study_master_ultimate.sqlite3"


def cache_dir() -> Path:
    root = data_dir() / "cache"
    root.mkdir(parents=True, exist_ok=True)
    return root
