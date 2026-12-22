"""Paths, environment and the bundled FFmpeg."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

USER_AGENT = "Chipper/0.1 (+https://github.com/snowjug/Chipper)"


def load_env() -> None:
    from dotenv import load_dotenv

    load_dotenv(Path.cwd() / ".env", override=False)
    # Windows without developer mode warns on every model download; the cache still works.
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    # Harmless decoder chatter while sampling frames for faces.
    os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")


def home() -> Path:
    """Where runs, downloads and caches live (kept outside the repository)."""
    # Absolute, because FFmpeg runs from inside each clip's work folder.
    path = Path(os.environ.get("CHIPPER_HOME") or Path.home() / "chipper-runs")
    return path.expanduser().resolve()


def broll_library() -> Path:
    return Path(os.environ.get("CHIPPER_BROLL_DIR") or "broll").expanduser().resolve()


def ffmpeg_exe() -> str:
    if custom := os.environ.get("CHIPPER_FFMPEG"):
        return custom
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def js_runtimes() -> dict:
    """yt-dlp needs a JavaScript runtime for YouTube; use whichever is installed."""
    found = {name: {} for name in ("deno", "node", "bun") if shutil.which(name)}
    return found or {"deno": {}}
