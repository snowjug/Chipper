"""Scout: find popular videos for a topic (Creative Commons unless asked otherwise)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus

from .config import js_runtimes

# YouTube's "Creative Commons" search filter, double URL encoded as the site does it.
CC_FILTER = "EgIwAQ%253D%253D"


@dataclass
class Found:
    id: str
    title: str
    url: str
    duration: float
    views: int
    uploader: str


def search_url(query: str, cc_only: bool = True) -> str:
    url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
    return f"{url}&sp={CC_FILTER}" if cc_only else url


def rank(entries: list[dict], min_seconds: float, max_seconds: float) -> list[Found]:
    found = []
    for entry in entries:
        duration = entry.get("duration")
        if not duration or not min_seconds <= duration <= max_seconds:
            continue
        if entry.get("live_status") in {"is_live", "is_upcoming"}:
            continue
        found.append(
            Found(
                id=entry.get("id", ""),
                title=entry.get("title") or "",
                url=entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id')}",
                duration=duration,
                views=entry.get("view_count") or 0,
                uploader=entry.get("uploader") or entry.get("channel") or "",
            )
        )
    return sorted(found, key=lambda f: f.views, reverse=True)


def scout(
    query: str,
    limit: int = 10,
    cc_only: bool = True,
    min_seconds: float = 60,
    max_seconds: float = 3600,
) -> list[Found]:
    import yt_dlp

    options = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "playlistend": max(limit * 4, 20),
        "js_runtimes": js_runtimes(),
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(search_url(query, cc_only), download=False)
    return rank(info.get("entries") or [], min_seconds, max_seconds)[:limit]
