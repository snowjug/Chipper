"""Reviewer: metadata for each clip and a local page where you approve them."""

from __future__ import annotations

import html
import json
from pathlib import Path

from .ingest import Source
from .rights import is_reusable_license

# YouTube's Creative Commons option is CC BY 3.0; attribution needs a link to the licence.
CC_BY_URL = "https://creativecommons.org/licenses/by/3.0/"


def description(source: Source, clip: dict) -> str:
    lines = [clip["title"], ""]
    if clip["hashtags"]:
        lines.append(" ".join(clip["hashtags"]))
    if source.url:
        lines.append(f"Original: {source.title} by {source.uploader}, {source.url}")
    if source.license:
        lines.append(f"Licence: {source.license} (edited: trimmed, captioned, cutaways added)")
        if is_reusable_license(source.license):
            lines.append(CC_BY_URL)
    credits = [c for c in clip["broll_credits"] if not c.startswith("Local file")]
    if credits:
        lines += ["", "B-roll:"] + [f"- {c}" for c in credits]
    return "\n".join(lines).strip()


def _clock(seconds: float) -> str:
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _card(clip: dict) -> str:
    e = html.escape
    bars = "".join(
        f'<li><span>{e(name)}</span><i style="width:{min(abs(value), 3) * 30:.0f}px"'
        f' class="{"neg" if value < 0 else ""}"></i><b>{value:+.2f}</b></li>'
        for name, value in clip["signals"].items()
    )
    return f"""
<article>
  <video controls preload="metadata" src="clips/{e(clip['file'])}"></video>
  <h2>{e(clip['title'])}</h2>
  <p class="meta">{_clock(clip['start'])}–{_clock(clip['end'])} in the source ·
     score {clip['score']:.2f} · {e(clip['layout'])} layout ·
     {len(clip['broll_credits'])} B-roll</p>
  <ul>{bars}</ul>
  <textarea readonly rows="7">{e(clip['description'])}</textarea>
  <button onclick="navigator.clipboard.writeText(this.previousElementSibling.value);
    this.textContent='Copied'">Copy description</button>
</article>"""


def write_page(run_dir: Path, source: Source, clips: list[dict]) -> Path:
    e = html.escape
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chipper review: {e(source.title)}</title>
<style>
 body{{margin:0;padding:32px;background:#0b0a12;color:#f1f5f9;
   font:15px/1.5 "Segoe UI",system-ui,sans-serif}}
 h1{{margin:0 0 4px}} .rights{{color:#34d399;margin:0 0 28px}}
 main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:24px}}
 article{{background:#15132180;border:1px solid #ffffff14;border-radius:16px;padding:16px}}
 video{{width:100%;aspect-ratio:9/16;border-radius:10px;background:#000}}
 h2{{font-size:17px;margin:12px 0 4px}} .meta{{color:#a8a3bd;margin:0 0 8px;font-size:13px}}
 ul{{list-style:none;padding:0;margin:0 0 10px;font-size:12px;color:#a8a3bd}}
 li{{display:flex;align-items:center;gap:8px}} li span{{width:80px}}
 li i{{height:6px;border-radius:3px;background:#facc15}} li i.neg{{background:#f43f5e}}
 textarea{{width:100%;box-sizing:border-box;background:#0b0a12;color:#e2e8f0;
   border:1px solid #ffffff20;border-radius:8px;padding:8px;font:12px/1.4 inherit}}
 button{{margin-top:8px;background:#facc15;border:0;border-radius:8px;padding:8px 14px;
   font-weight:600;cursor:pointer}}
</style></head><body>
<h1>{e(source.title)}</h1>
<p class="rights">Rights: {e(source.rights)}. Watch every clip before you post it.</p>
<main>{"".join(_card(c) for c in clips)}</main>
</body></html>"""
    target = run_dir / "review.html"
    target.write_text(page, encoding="utf-8")
    (run_dir / "clips.json").write_text(json.dumps(clips, indent=2), encoding="utf-8")
    return target
