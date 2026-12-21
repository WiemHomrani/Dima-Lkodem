"""Data directory and persistent settings (language)."""
import json
import os
import sys
from pathlib import Path

LANGUAGES = ("fr", "en", "ar")


def data_dir() -> Path:
    override = os.environ.get("DIMA_DATA_DIR")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "DimaLkodem"
    else:
        base = Path.home() / ".dima_lkodem"
    base.mkdir(parents=True, exist_ok=True)
    (base / "media").mkdir(exist_ok=True)
    return base


class Settings:
    def __init__(self, directory: Path):
        self.path = Path(directory) / "settings.json"
        self._data = {"language": "fr"}
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._data.update(loaded)
            except (OSError, ValueError):
                pass  # keep defaults; never crash on a corrupt settings file

    @property
    def language(self) -> str:
        lang = self._data.get("language", "fr")
        return lang if lang in LANGUAGES else "fr"

    @language.setter
    def language(self, value: str):
        if value not in LANGUAGES:
            raise ValueError(value)
        self._data["language"] = value
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)
