"""Producer: turn a transcript into scored moments using cheap, explainable signals."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from .transcribe import SAMPLE_RATE, Word

FRAME_SECONDS = 0.5
SENTENCE_END = re.compile(r"[.?!…।][\"')\]]*$")
OPENERS = re.compile(
    r"^(what|why|how|imagine|wait|listen|look|did you|have you|do you|here'?s|this is|you|"
    r"nobody|everyone|never|the (most|biggest|worst|best|first|only|craziest))\b",
    re.IGNORECASE,
)
STRONG = frozenset(
    "never best worst biggest most first only secret crazy insane amazing incredible unbelievable "  # noqa: SIM905
    "shocking huge massive impossible truth mistake wrong love hate dead million billion free wow "
    "omg dangerous forever nobody everything nothing".split()
)
PROMO = re.compile(
    r"\b(subscribe|sponsor(ed)?|like and subscribe|link in the description|patreon|promo code|"
    r"thanks for watching|smash (that|the) like)\b",
    re.IGNORECASE,
)
WEIGHTS = {
    "replay": 2.0,
    "energy": 1.2,
    "hook": 1.0,
    "excitement": 1.0,
    "pacing": 0.6,
    "clean": 0.6,
    "length": 0.3,
    "promo": 2.0,
}


@dataclass
class Sentence:
    words: list[Word]

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return self.words[-1].end

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


@dataclass
class Moment:
    start: float
    end: float
    words: list[Word]
    score: float = 0.0
    signals: dict[str, float] = field(default_factory=dict)
    title: str = ""
    hook: str = ""
    hashtags: list[str] = field(default_factory=list)
    broll: list[tuple[str, str]] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


def sentences(words: list[Word], max_gap: float = 0.7, max_seconds: float = 15.0) -> list[Sentence]:
    result: list[Sentence] = []
    current: list[Word] = []
    for index, word in enumerate(words):
        current.append(word)
        nxt = words[index + 1] if index + 1 < len(words) else None
        if (
            SENTENCE_END.search(word.text)
            or nxt is None
            or nxt.start - word.end > max_gap
            or word.end - current[0].start >= max_seconds
        ):
            result.append(Sentence(current))
            current = []
    return result


def windows(items: list[Sentence], min_len: float, max_len: float) -> list[tuple[int, int]]:
    spans = []
    for i, first in enumerate(items):
        for j in range(i, len(items)):
            duration = items[j].end - first.start
            if duration > max_len:
                break
            if duration >= min_len:
                spans.append((i, j))
    if spans or not items:
        return spans
    # Short or sparse videos: take the longest run that still fits from every start.
    for i, first in enumerate(items):
        j = i
        while j + 1 < len(items) and items[j + 1].end - first.start <= max_len:
            j += 1
        spans.append((i, j))
    return spans


def loudness_db(audio: np.ndarray) -> np.ndarray:
    size = int(SAMPLE_RATE * FRAME_SECONDS)
    count = len(audio) // size
    if count == 0:
        return np.zeros(1)
    frames = np.asarray(audio[: count * size], dtype=np.float64).reshape(count, size)
    return 20 * np.log10(np.sqrt(np.mean(frames**2, axis=1)) + 1e-8)


def _energy(db: np.ndarray, mean: float, std: float, start: float, end: float) -> float:
    part = db[int(start / FRAME_SECONDS) : math.ceil(end / FRAME_SECONDS)]
    if not len(part):
        return 0.0
    z = float(np.clip((part.mean() - mean) / std, -2, 2))
    return z + float(np.mean(part > mean + std))


class Replay:
    """YouTube's "most replayed" graph, normalised; the always-high intro is flattened."""

    def __init__(self, heatmap: list[dict] | None, duration: float):
        self.points = []
        if not heatmap:
            return
        values = [float(p["value"]) for p in heatmap]
        median = float(np.median(values))
        intro = max(10.0, 0.03 * duration)
        for point, value in zip(heatmap, values, strict=True):
            if point["start_time"] < intro:
                value = min(value, median)
            self.points.append((float(point["start_time"]), float(point["end_time"]), value))
        cleaned = [p[2] for p in self.points]
        self.mean, self.std = float(np.mean(cleaned)), float(np.std(cleaned)) or 1.0

    def score(self, start: float, end: float) -> float:
        total = weight = 0.0
        for a, b, value in self.points:
            overlap = min(b, end) - max(a, start)
            if overlap > 0:
                total += value * overlap
                weight += overlap
        if not weight:
            return 0.0
        return float(np.clip((total / weight - self.mean) / self.std, -2, 3))


def _plain(word: str) -> str:
    return re.sub(r"[^a-z']", "", word.lower())


def hook_score(first: str) -> float:
    score = 0.0
    if "?" in first:
        score += 1.0
    if OPENERS.match(first.strip()):
        score += 0.8
    if re.search(r"\d|\$|₹", first):
        score += 0.4
    if any(_plain(w) in STRONG for w in first.split()):
        score += 0.4
    return score


def pacing_score(words: list[Word], duration: float) -> float:
    rate = len(words) / max(duration, 1e-6)
    score = min(rate / 2.0, 1.0) if rate <= 3.5 else max(0.6, 1 - (rate - 3.5) / 3)
    longest_gap = max((b.start - a.end for a, b in zip(words, words[1:], strict=False)), default=0)
    return score - 0.5 if longest_gap > 2.0 else score


def rank(
    words: list[Word],
    audio: np.ndarray,
    duration: float,
    heatmap: list[dict] | None = None,
    min_len: float = 20,
    max_len: float = 45,
) -> list[Moment]:
    """Every sentence-bounded window, scored, best first."""
    items = sentences(words)
    db = loudness_db(audio)
    voiced = db[db > -50] if np.any(db > -50) else db
    mean, std = float(voiced.mean()), float(voiced.std()) or 1.0
    replay = Replay(heatmap, duration)

    moments = []
    for i, j in windows(items, min_len, max_len):
        chunk = [w for s in items[i : j + 1] for w in s.words]
        start = max(0.0, chunk[0].start - 0.25)
        end = min(duration, chunk[-1].end + 0.4)
        length = end - start
        strong = sum(_plain(w.text) in STRONG for w in chunk) + sum("!" in w.text for w in chunk)
        signals = {
            "replay": replay.score(start, end),
            "energy": _energy(db, mean, std, start, end),
            "hook": hook_score(items[i].text),
            "excitement": min(strong / (length / 10), 2.0) / 2 if length else 0.0,
            "pacing": pacing_score(chunk, length),
            "clean": 1.0 if SENTENCE_END.search(chunk[-1].text) else 0.0,
            "length": 1 - min(abs(length - 30) / 30, 1),
            "promo": -1.0 if PROMO.search(" ".join(w.text for w in chunk)) else 0.0,
        }
        score = sum(WEIGHTS[name] * value for name, value in signals.items())
        moments.append(
            Moment(
                start=round(start, 3),
                end=round(end, 3),
                words=chunk,
                score=round(score, 3),
                signals={k: round(v, 2) for k, v in signals.items() if round(v, 2)},
            )
        )
    return sorted(moments, key=lambda m: m.score, reverse=True)


def overlaps(a: Moment, b: Moment, gap: float = 1.0) -> bool:
    return a.start < b.end + gap and b.start < a.end + gap


def non_overlapping(moments: list[Moment], count: int, taken: list[Moment] | None = None):
    chosen = list(taken or [])
    for moment in moments:
        if len(chosen) >= count:
            break
        if not any(overlaps(moment, other) for other in chosen):
            chosen.append(moment)
    return chosen
