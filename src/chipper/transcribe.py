"""Listener: word-level transcription with faster-whisper, language by language."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from .config import ffmpeg_exe

SAMPLE_RATE = 16000
CHUNK = 30 * SAMPLE_RATE
DETECT_MODEL = "tiny"  # only tells languages apart, so speed matters more than accuracy
# For non-English speech, where the small models garble and crawl (1.6 GB download).
STRONG_MODEL = "large-v3-turbo"

Span = tuple[float, float, str]  # start and end in seconds, language code


@dataclass
class Word:
    start: float
    end: float
    text: str


def load_audio(path: Path):
    """Mono 16 kHz float32, decoded with the bundled FFmpeg (no PyAV version pitfalls)."""
    result = subprocess.run(
        [ffmpeg_exe(), "-nostdin", "-loglevel", "error", "-i", str(path),
         "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"],
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(f"Could not read the audio: {result.stderr.decode(errors='replace')}")
    return np.frombuffer(result.stdout, dtype=np.float32).copy()


@lru_cache(maxsize=3)
def _model(size: str):
    from faster_whisper import WhisperModel

    return WhisperModel(size, device="cpu", compute_type="int8")


def detect_language(audio) -> tuple[str, float]:
    language, probability, _ = _model(DETECT_MODEL).detect_language(audio, vad_filter=True)
    return language, probability


def language_spans(audio, detect: Callable[[np.ndarray], tuple[str, float]]) -> list[Span]:
    """Which language is spoken where, checked every 30 s so mid-video switches are caught."""
    total = len(audio)
    starts = list(range(0, total, CHUNK))
    if len(starts) > 1 and total - starts[-1] < CHUNK // 3:
        starts.pop()  # too short to judge on its own
    ends = [*starts[1:], total]
    heard = [detect(audio[start:end]) for start, end in zip(starts, ends, strict=True)]

    # Music or silence gives unsure guesses; those take the language around them.
    current = next((language for language, p in heard if p >= 0.5), heard[0][0])
    spans: list[Span] = []
    for (language, probability), start, end in zip(heard, starts, ends, strict=True):
        if probability >= 0.5:
            current = language
        if spans and spans[-1][2] == current:
            spans[-1] = (spans[-1][0], end / SAMPLE_RATE, current)
        else:
            spans.append((start / SAMPLE_RATE, end / SAMPLE_RATE, current))
    return spans


def recognise(audio, model_size: str, language: str, offset: float = 0.0) -> list[Word]:
    segments, _ = _model(model_size).transcribe(
        audio,
        language=language,
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
        condition_on_previous_text=False,  # stops repetition loops
    )
    words = []
    for segment in segments:
        for word in segment.words or []:
            if text := word.word.strip():
                start, end = word.start + offset, word.end + offset
                words.append(Word(round(start, 3), round(end, 3), text))
    return words


def transcribe(
    audio,
    model_size: str = "small",
    language: str | None = None,
    cache: Path | None = None,
    non_english_model: str = STRONG_MODEL,
) -> tuple[list[Word], list[Span]]:
    """Words plus the language spans they were heard in. Small models garble (and crawl
    through) non-English speech, so those spans go to the stronger model."""
    key = {"model": model_size, "other": non_english_model, "language": language}
    if cache and cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
        if data.get("key") == key:
            return [Word(*w) for w in data["words"]], [tuple(s) for s in data["spans"]]

    if language:
        spans = [(0.0, len(audio) / SAMPLE_RATE, language)]
    else:
        spans = language_spans(audio, detect_language)
    words = []
    for start, end, spoken in spans:
        part = audio[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)]
        size = model_size if spoken == "en" else non_english_model
        words += recognise(part, size, spoken, start)

    if cache:
        payload = {"key": key, "spans": spans, "words": [[w.start, w.end, w.text] for w in words]}
        cache.write_text(json.dumps(payload), encoding="utf-8")
    return words, spans
