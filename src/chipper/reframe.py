"""Editor: decide how to fit the source into a 1080x1920 frame."""

from __future__ import annotations

from pathlib import Path

import numpy as np

LAYOUTS = ("auto", "face", "center", "blur")


def steady_position(positions: list[float], needed: int) -> float | None:
    """The median position, only if the face mostly stays there.

    A fixed crop cannot follow camera cuts or several speakers, so those get no position
    and the whole frame is shown instead.
    """
    if len(positions) < needed:
        return None
    median = float(np.median(positions))
    steady = np.mean(np.abs(np.array(positions) - median) <= 0.12)
    return median if steady >= 0.7 else None


def face_position(path: Path, start: float, end: float, samples: int = 16) -> float | None:
    """Horizontal position (0..1) of the speaker's face, or None if a fixed crop would not work."""
    import cv2

    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    capture = cv2.VideoCapture(str(path))
    positions = []
    try:
        for moment in np.linspace(start, end, samples + 2)[1:-1]:
            capture.set(cv2.CAP_PROP_POS_MSEC, float(moment) * 1000)
            ok, frame = capture.read()
            if not ok:
                continue
            scale = 640 / frame.shape[1]
            gray = cv2.cvtColor(cv2.resize(frame, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, 1.1, 6, minSize=(36, 36))
            if len(faces):
                x, _, w, _ = max(faces, key=lambda f: f[2] * f[3])
                positions.append((x + w / 2) / gray.shape[1])
    finally:
        capture.release()
    return steady_position(positions, needed=max(3, samples // 3))


def choose_layout(requested: str, width: int, height: int, face_x: float | None) -> str:
    if width / height <= 9 / 16 + 0.01:
        return "center"
    if requested in ("center", "blur"):
        return requested
    if requested == "face":
        return "face" if face_x is not None else "center"
    return "face" if face_x is not None else "blur"


def layout_filter(layout: str, face_x: float | None) -> str:
    cover = "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos"
    if layout == "face":
        # Quoted so the commas stay inside the expression.
        x = f"clip(iw*{face_x:.4f}-540,0,iw-1080)"
        return f"{cover},crop=1080:1920:x='{x}'"
    if layout == "blur":
        return (
            "split=2[bg][fg];"
            f"[bg]{cover},crop=1080:1920,boxblur=24:3,eq=brightness=-0.12[bg2];"
            "[fg]scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos[fg2];"
            "[bg2][fg2]overlay=(W-w)/2:(H-h)/2"
        )
    return f"{cover},crop=1080:1920"
