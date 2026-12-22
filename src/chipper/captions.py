"""Captioner: word-by-word highlighted captions as an ASS subtitle file."""

from __future__ import annotations

import sys

from .transcribe import Word

WIDTH, HEIGHT = 1080, 1920
HIGHLIGHT = r"\1c&H15CCFA&\fscx112\fscy112"  # ASS colours are BGR: this is #FACC15


def default_font() -> str:
    return "Arial Black" if sys.platform in ("win32", "darwin") else "DejaVu Sans"


def group_words(
    words: list[Word], max_chars: int = 16, max_words: int = 3, max_gap: float = 0.6
) -> list[list[Word]]:
    groups: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        if current:
            length = sum(len(w.text) + 1 for w in current) + len(word.text)
            previous = current[-1]
            if (
                len(current) >= max_words
                or length > max_chars
                or word.start - previous.end > max_gap
                or previous.text.rstrip("\"'").endswith((".", "?", "!", ",", ";", ":", "।"))
            ):
                groups.append(current)
                current = []
        current.append(word)
    if current:
        groups.append(current)
    return groups


def timestamp(seconds: float) -> str:
    centis = max(0, round(seconds * 100))
    hours, centis = divmod(centis, 360000)
    minutes, centis = divmod(centis, 6000)
    secs, centis = divmod(centis, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def escape(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def _display(word: str) -> str:
    return escape(word).strip(" ,;:.\"").upper() or escape(word)


def _event(layer: int, start: float, end: float, style: str, text: str) -> str:
    return f"Dialogue: {layer},{timestamp(start)},{timestamp(end)},{style},,0,0,0,,{text}"


def caption_events(words: list[Word], clip_start: float, duration: float) -> list[str]:
    groups = group_words(words)
    events = []
    for g, group in enumerate(groups):
        following = groups[g + 1][0].start if g + 1 < len(groups) else clip_start + duration
        group_end = min(group[-1].end + 0.35, following)
        for i, word in enumerate(group):
            start = word.start if i else group[0].start
            end = group[i + 1].start if i + 1 < len(group) else group_end
            a, b = start - clip_start, min(end - clip_start, duration)
            if b - a <= 0:
                continue
            parts = [
                f"{{{HIGHLIGHT}}}{_display(w.text)}{{\\r}}" if j == i else _display(w.text)
                for j, w in enumerate(group)
            ]
            events.append(_event(1, a, b, "Caption", " ".join(parts)))
    return events


def build_ass(
    words: list[Word],
    clip_start: float,
    duration: float,
    hook: str = "",
    credit: str = "",
    font: str | None = None,
) -> str:
    font = font or default_font()
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font},88,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,3,2,60,60,520,1
Style: Hook,{font},60,&H00000000,&H000000FF,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,14,0,8,90,90,230,1
Style: Credit,Arial,30,&H50FFFFFF,&H000000FF,&H80000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,7,36,36,48,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""  # noqa: E501
    events = []
    if hook:
        events.append(_event(2, 0, min(3.0, duration), "Hook", escape(hook).upper()))
    if credit:
        events.append(_event(0, 0, duration, "Credit", escape(credit)))
    events += caption_events(words, clip_start, duration)
    return header + "\n".join(events) + "\n"
