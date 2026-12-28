"""Read the ExeWiz SDK v1 environment in a native Python application."""
import os
import re
from pathlib import Path


def available():
    return os.environ.get("EXEWIZ_SDK_VERSION") == "1"


def get(name):
    if not available():
        raise RuntimeError("ExeWiz SDK v1 is unavailable")
    return os.environ[name]


def save_path(slot):
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", slot) is None:
        raise ValueError("Invalid ExeWiz save slot")
    return Path(get("EXEWIZ_SAVE_DIR")) / f"slot-{slot}.txt"
