"""Small wrappers around FFmpeg, PyAV and OpenCV."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import ffmpeg_exe


@dataclass
class MediaInfo:
    duration: float
    width: int
    height: int
    has_audio: bool


def probe(path: Path) -> MediaInfo:
    import av
    import cv2

    with av.open(str(path)) as container:
        video = next((s for s in container.streams if s.type == "video"), None)
        if video is None:
            raise ValueError(f"{path} has no video stream")
        if container.duration:
            duration = container.duration / av.time_base
        else:
            duration = float(video.duration * video.time_base)
        width, height = video.codec_context.width, video.codec_context.height
        has_audio = any(s.type == "audio" for s in container.streams)

    # OpenCV applies rotation metadata (phone videos); FFmpeg does the same when rendering.
    capture = cv2.VideoCapture(str(path))
    ok, frame = capture.read()
    capture.release()
    if ok:
        height, width = frame.shape[:2]
    return MediaInfo(float(duration), int(width), int(height), has_audio)


def run_ffmpeg(args: list[str], cwd: Path | None = None) -> None:
    command = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args]
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode:
        raise RuntimeError(f"FFmpeg failed:\n{result.stderr[-3000:]}")
