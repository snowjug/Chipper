"""Turn a URL or a local file into a rights-checked source on disk."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import ffmpeg_exe, js_runtimes
from .media import probe
from .rights import check_rights


@dataclass
class Source:
    id: str
    title: str
    path: str
    run_dir: str
    rights: str
    uploader: str = ""
    url: str | None = None
    license: str | None = None
    duration: float = 0.0
    width: int = 0
    height: int = 0
    heatmap: list[dict] = field(default_factory=list)

    def save(self) -> None:
        path = Path(self.run_dir) / "info.json"
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


def is_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def slugify(text: str, limit: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:limit].rstrip("-") or "video"


def load(value: str, runs: Path, permission: str | None = None) -> Source:
    fetch = _from_url if is_url(value) else _from_file
    source = fetch(value, runs, permission)
    info = probe(Path(source.path))
    if not info.has_audio:
        raise ValueError("The video has no audio, so there is nothing to caption.")
    source.duration, source.width, source.height = info.duration, info.width, info.height
    source.save()
    return source


def _from_file(value: str, runs: Path, permission: str | None) -> Source:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"No such file: {path}")
    rights = check_rights(is_url=False, license_name=None, permission=permission)
    stat = path.stat()
    digest = hashlib.sha1(f"{path}|{stat.st_size}|{stat.st_mtime_ns}".encode()).hexdigest()[:8]
    run_dir = runs / f"{slugify(path.stem)}-{digest}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return Source(digest, path.stem, str(path), str(run_dir), rights)


def _from_url(url: str, runs: Path, permission: str | None) -> Source:
    import yt_dlp

    base = {"quiet": True, "no_warnings": True, "noplaylist": True, "js_runtimes": js_runtimes()}
    with yt_dlp.YoutubeDL(base) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get("_type") == "playlist":
        raise ValueError("Give a single video, not a playlist or channel.")
    if info.get("is_live"):
        raise ValueError("The stream is still live; try again when it has ended.")

    # Checked before downloading a single byte of video.
    rights = check_rights(is_url=True, license_name=info.get("license"), permission=permission)

    run_dir = runs / f"{slugify(info.get('title') or 'video')}-{slugify(info['id'], 16)}"
    run_dir.mkdir(parents=True, exist_ok=True)
    target = run_dir / "source.mp4"
    if not target.exists():
        options = {
            **base,
            "format": (
                "bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[vcodec^=avc1][height<=1080]"
                "/bv*[height<=1080]+ba/b[height<=1080]/b"
            ),
            "merge_output_format": "mp4",
            "outtmpl": str(run_dir / "source.%(ext)s"),
            "ffmpeg_location": ffmpeg_exe(),
            "noprogress": True,
        }
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([info.get("webpage_url") or url])
        if not target.exists():
            downloaded = next(iter(sorted(run_dir.glob("source.*"))), None)
            if downloaded is None:
                raise RuntimeError("Download finished but no file was written.")
            target = downloaded

    return Source(
        id=info["id"],
        title=info.get("title") or info["id"],
        path=str(target),
        run_dir=str(run_dir),
        rights=rights,
        uploader=info.get("uploader") or info.get("channel") or "",
        url=info.get("webpage_url") or url,
        license=info.get("license"),
        heatmap=info.get("heatmap") or [],
    )
