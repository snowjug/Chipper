"""B-roll Director: decide when to cut away, what to show, and fetch licensed media."""

from __future__ import annotations

import hashlib
import html
import os
import re
import string
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from .config import USER_AGENT, broll_library, home
from .transcribe import Word

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv"}

# Spoken words that have an obvious picture, mapped to a search query.
VISUALS = {
    "money": "banknotes money", "dollar": "banknotes money", "cash": "banknotes money",
    "bitcoin": "bitcoin coin", "bank": "bank building", "gold": "gold bars",
    "rocket": "rocket launch", "launch": "rocket launch", "space": "outer space nebula",
    "satellite": "satellite in orbit", "astronaut": "astronaut spacewalk",
    "moon": "full moon", "lunar": "full moon", "mars": "planet mars",
    "earth": "planet earth from space", "comet": "comet in the night sky",
    "asteroid": "asteroid", "meteor": "meteor shower", "crater": "lunar crater",
    "nasa": "rocket launch",
    "sun": "sun solar flare", "star": "starry night sky", "galaxy": "spiral galaxy",
    "planet": "planets solar system", "telescope": "space telescope",
    "ocean": "ocean waves", "sea": "ocean waves", "river": "river landscape",
    "mountain": "mountain peak", "forest": "forest trees", "desert": "sand desert",
    "volcano": "volcano eruption", "storm": "lightning storm", "fire": "fire flames",
    "snow": "snowy landscape", "ice": "glacier ice", "water": "water splash",
    "city": "city skyline at night", "building": "skyscraper", "house": "house exterior",
    "school": "classroom", "college": "university campus", "university": "university campus",
    "hospital": "hospital building", "doctor": "doctor with stethoscope",
    "car": "sports car", "plane": "airliner in flight", "airplane": "airliner in flight",
    "train": "high speed train", "ship": "ship at sea", "road": "highway road",
    "computer": "computer keyboard", "phone": "smartphone in hand", "internet": "server room",
    "robot": "humanoid robot", "ai": "computer circuit board", "brain": "human brain",
    "heart": "red heart", "food": "food dishes", "pizza": "pizza", "coffee": "coffee cup",
    "dog": "dog portrait", "cat": "cat portrait", "lion": "lion", "shark": "shark underwater",
    "bird": "bird in flight", "horse": "running horse",
    "book": "old books library", "music": "concert crowd", "game": "video game controller",
    "football": "football stadium", "soccer": "football stadium", "basketball": "basketball game",
    "cricket": "cricket match", "gym": "gym weights", "clock": "clock face",
    "war": "historic war memorial", "police": "police car", "king": "royal crown",
    "science": "science laboratory", "laboratory": "science laboratory", "engine": "jet engine",
    # Hindi
    "पैसा": "banknotes money", "पैसे": "banknotes money", "पानी": "water splash",
    "चांद": "full moon", "चाँद": "full moon", "अंतरिक्ष": "outer space nebula",
    "रॉकेट": "rocket launch", "शहर": "city skyline at night", "स्कूल": "classroom",
    "कॉलेज": "university campus", "डॉक्टर": "doctor with stethoscope", "गाड़ी": "sports car",
    "कार": "sports car", "फोन": "smartphone in hand", "कंप्यूटर": "computer keyboard",
    "क्रिकेट": "cricket match", "पहाड़": "mountain peak", "समुद्र": "ocean waves",
}


_EDGES = string.punctuation + "“”‘’…।॥"


def normalize(word: str) -> str:
    """Lower-case and trim punctuation; letters of any script are kept."""
    text = word.lower().replace("’", "'").strip(_EDGES).removesuffix("'s")
    if text not in VISUALS and len(text) > 3 and text.endswith("s") and not text.endswith("ss"):
        text = text[:-1]
    return text


@dataclass
class Cue:
    start: float
    end: float
    query: str
    word: str


@dataclass
class Asset:
    path: str
    kind: str  # "image" or "video"
    credit: str


def plan(
    words: list[Word],
    clip_start: float,
    clip_end: float,
    ideas: list[tuple[str, str]] | None = None,
    max_cues: int = 4,
    min_gap: float = 4.0,
    first_after: float = 2.5,
    length: float = 2.5,
) -> list[Cue]:
    """Times are relative to the clip. The first seconds and the last one stay on the speaker."""
    duration = clip_end - clip_start
    wanted = {normalize(word): query for word, query in ideas or [] if normalize(word)}
    candidates = [(w, wanted[normalize(w.text)]) for w in words if normalize(w.text) in wanted]
    candidates += [(w, VISUALS[normalize(w.text)]) for w in words if normalize(w.text) in VISUALS]

    cues: list[Cue] = []
    for word, query in candidates:
        if len(cues) >= max_cues:
            break
        start = max(0.0, word.start - clip_start - 0.1)
        end = min(start + length, duration - 1.0)
        if start < first_after or end - start < 1.2:
            continue
        if any(c.query == query or (start < c.end + min_gap and c.start < end + min_gap)
               for c in cues):
            continue
        cues.append(Cue(round(start, 2), round(end, 2), query, normalize(word.text)))
    return sorted(cues, key=lambda c: c.start)


def _cached_download(url: str, suffix: str) -> Path:
    cache = home() / "cache" / "broll"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"{hashlib.sha1(url.encode()).hexdigest()[:16]}{suffix}"
    if not target.exists():
        with requests.get(url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=60) as r:
            r.raise_for_status()
            partial = target.with_suffix(".part")
            with partial.open("wb") as handle:
                for chunk in r.iter_content(1 << 16):
                    handle.write(chunk)
            partial.replace(target)
    return target


class LocalLibrary:
    """Your own footage: a file named rocket-launch.mp4 answers "rocket"."""

    name = "local library"

    def __init__(self, folder: Path | None = None):
        self.folder = folder or broll_library()

    def find(self, cue: Cue, used: set[str]) -> Asset | None:
        if not self.folder.is_dir():
            return None
        wanted = {cue.word} | {normalize(t) for t in cue.query.split()}
        for path in sorted(self.folder.iterdir()):
            suffix = path.suffix.lower()
            tokens = {normalize(t) for t in re.split(r"[^A-Za-z]+", path.stem) if t}
            if suffix in IMAGE_EXT | VIDEO_EXT and str(path) not in used and tokens & wanted:
                kind = "image" if suffix in IMAGE_EXT else "video"
                return Asset(str(path), kind, f"Local file {path.name}")
        return None


class Pexels:
    name = "Pexels"

    def __init__(self, key: str):
        self.key = key

    def find(self, cue: Cue, used: set[str]) -> Asset | None:
        response = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": cue.query, "per_page": 5, "orientation": "portrait"},
            headers={"Authorization": self.key, "User-Agent": USER_AGENT},
            timeout=30,
        )
        response.raise_for_status()
        for video in response.json().get("videos", []):
            files = [
                f for f in video.get("video_files", [])
                if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 1280
            ]
            if not files:
                continue
            best = min(files, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0))
            path = str(_cached_download(best["link"], ".mp4"))
            if path not in used:
                credit = f"Video by {video['user']['name']} on Pexels: {video['url']}"
                return Asset(path, "video", credit)
        return None


ALLOWED_LICENCE = re.compile(r"^(public domain|cc0|cc by \d)", re.IGNORECASE)
NOT_PHOTOS = re.compile(
    r"\b(map|logo|flag|diagram|chart|icon|coat of arms|seal|signature|poster|stamp|cover|"
    r"screenshot|drawing|graph)\b",
    re.IGNORECASE,
)


def _clean_html(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip()


def commons_candidates(pages: list[dict]) -> list[tuple[str, str]]:
    """(download url, credit) for freely licensed photos, in search order."""
    results = []
    for page in sorted(pages, key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = (meta.get("LicenseShortName") or {}).get("value", "")
        title = page.get("title", "").removeprefix("File:")
        if not ALLOWED_LICENCE.match(licence):
            continue
        if info.get("mime") != "image/jpeg" or NOT_PHOTOS.search(title.replace("_", " ")):
            continue
        if (info.get("width") or 0) < 1000 or (info.get("height") or 0) < 700:
            continue
        artist = _clean_html((meta.get("Artist") or {}).get("value", "")) or "unknown author"
        credit = f"{artist[:80]} ({licence}), Wikimedia Commons: {info.get('descriptionurl')}"
        results.append((info.get("thumburl") or info.get("url"), credit))
    return results


class Commons:
    """Free photos from Wikimedia Commons; no key. Only public domain, CC0 and CC BY."""

    name = "Wikimedia Commons"
    api = "https://commons.wikimedia.org/w/api.php"
    attempts = 4

    def _search(self, query: str) -> list[dict]:
        for attempt in range(self.attempts):
            response = requests.get(
                self.api,
                params={
                    "action": "query",
                    "format": "json",
                    "generator": "search",
                    "gsrsearch": f"{query} filetype:bitmap",
                    "gsrnamespace": 6,
                    "gsrlimit": 25,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime|extmetadata",
                    "iiurlwidth": 1920,
                },
                headers={"User-Agent": USER_AGENT},
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            if "error" not in data:
                return list((data.get("query") or {}).get("pages", {}).values())
            # "Search is too busy" arrives with HTTP 200, so back off and retry.
            if attempt + 1 < self.attempts:
                time.sleep(2 ** (attempt + 1))
        raise ValueError(data["error"].get("info", "search failed"))

    def find(self, cue: Cue, used: set[str]) -> Asset | None:
        for url, credit in commons_candidates(self._search(cue.query)):
            path = str(_cached_download(url, ".jpg"))
            if path not in used:
                return Asset(path, "image", credit)
        return None


def providers() -> list:
    chain: list = [LocalLibrary()]
    if key := os.environ.get("PEXELS_API_KEY"):
        chain.append(Pexels(key))
    chain.append(Commons())
    return chain


def fetch(cues: list[Cue], sources: list, log=print) -> list[tuple[Cue, Asset]]:
    found: list[tuple[Cue, Asset]] = []
    used: set[str] = set()
    for cue in cues:
        for source in sources:
            try:
                asset = source.find(cue, used)
            except (requests.RequestException, KeyError, ValueError) as error:
                log(f"    B-roll: {source.name} failed for '{cue.query}': {error}")
                continue
            if asset:
                used.add(asset.path)
                found.append((cue, asset))
                break
        else:
            log(f"    B-roll: nothing suitable found for '{cue.query}'")
    return found
