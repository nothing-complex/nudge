"""Preferences for the standalone Element bridge."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def settings_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base / "TangentMidi" / "ElementBridge" / "screens.json"


def load_screensaver(path: Path) -> bool:
    try:
        preferences = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return True
    if isinstance(preferences, dict) and isinstance(preferences.get("screensaver"), bool):
        return preferences["screensaver"]
    return True


def save_screensaver(path: Path, enabled: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp",
                                delete=False) as output:
            temporary = Path(output.name)
            json.dump({"screensaver": enabled}, output)
            output.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
