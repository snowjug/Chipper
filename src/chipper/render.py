"""Render one vertical clip: reframed video, B-roll cutaways, captions, loud audio."""

from __future__ import annotations

from pathlib import Path

from .broll import Asset, Cue
from .media import run_ffmpeg
from .reframe import layout_filter

FPS = 30
FADE = 0.18


def broll_input(cue: Cue, asset: Asset) -> list[str]:
    length = f"{cue.end - cue.start:.3f}"
    if asset.kind == "image":
        return ["-loop", "1", "-framerate", str(FPS), "-t", length, "-i", asset.path]
    return ["-stream_loop", "-1", "-t", length, "-an", "-i", asset.path]


def broll_filter(index: int, cue: Cue, asset: Asset) -> str:
    length = cue.end - cue.start
    if asset.kind == "image":
        # Slow zoom so a still photo feels like footage; oversized first to avoid jitter.
        chain = (
            "scale=1620:2880:force_original_aspect_ratio=increase,crop=1620:2880,"
            "zoompan=z='min(1+0.0012*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s=1080x1920:fps={FPS}"
        )
    else:
        chain = (
            f"fps={FPS},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
        )
    return (
        f"[{index}:v]{chain},setsar=1,format=yuva420p,"
        f"fade=t=in:st=0:d={FADE}:alpha=1,"
        f"fade=t=out:st={max(0, length - FADE):.3f}:d={FADE}:alpha=1,"
        f"setpts=PTS-STARTPTS+{cue.start:.3f}/TB[b{index}]"
    )


def build_args(
    source: str,
    start: float,
    end: float,
    layout: str,
    face_x: float | None,
    broll: list[tuple[Cue, Asset]],
    ass_name: str,
    output: str,
) -> list[str]:
    duration = end - start
    args = ["-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", source]
    for cue, asset in broll:
        args += broll_input(cue, asset)

    graph = [
        f"[0:v]setpts=PTS-STARTPTS,fps={FPS},{layout_filter(layout, face_x)},setsar=1[v0]"
    ]
    last = "v0"
    for index, (cue, asset) in enumerate(broll, start=1):
        graph.append(broll_filter(index, cue, asset))
        graph.append(
            f"[{last}][b{index}]overlay=eof_action=pass:"
            f"enable='between(t,{cue.start:.3f},{cue.end:.3f})'[v{index}]"
        )
        last = f"v{index}"
    graph.append(f"[{last}]ass={ass_name},format=yuv420p[vout]")
    graph.append("[0:a]asetpts=PTS-STARTPTS,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")

    return args + [
        "-filter_complex", ";".join(graph),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "160k",
        "-t", f"{duration:.3f}",
        "-movflags", "+faststart",
        output,
    ]


def render(args: list[str], work_dir: Path) -> None:
    # The subtitle file is referenced by bare name, so no Windows path escaping is needed.
    run_ffmpeg(args, cwd=work_dir)
