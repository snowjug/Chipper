"""Command line: chipper run | scout | agent | doctor."""

from __future__ import annotations

import argparse
import os
import sys
import webbrowser

from . import __version__, config, pipeline, scout
from .llm import LLM
from .reframe import LAYOUTS
from .rights import RightsError
from .transcribe import STRONG_MODEL


def _render_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--clips", type=int, default=3, help="how many clips (default 3)")
    parser.add_argument("--min", type=float, default=20, dest="min_len", help="shortest, seconds")
    parser.add_argument("--max", type=float, default=45, dest="max_len", help="longest, seconds")
    parser.add_argument("--layout", choices=LAYOUTS, default="auto", help="9:16 framing")
    parser.add_argument("--model", default="small", help="Whisper size: tiny, base, small, medium")
    parser.add_argument("--non-english-model", default=STRONG_MODEL,
                        help=f"Whisper size for other languages (default {STRONG_MODEL}, 1.6 GB)")
    parser.add_argument("--language", help="spoken language code, e.g. en or hi (default: detect)")
    parser.add_argument("--no-broll", action="store_true", help="keep the camera on the speaker")
    parser.add_argument("--no-hook", action="store_true", help="no title card at the start")
    parser.add_argument("--no-llm", action="store_true", help="local scoring only")
    parser.add_argument("--open", action="store_true", help="open the review page when done")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="chipper", description="AI clipping agent.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="clip a video file or URL")
    run.add_argument("source", help="local video file or video URL")
    run.add_argument("--rights", help="why you may use it, if it is not Creative Commons")
    _render_options(run)

    find = commands.add_parser("scout", help="find popular videos for a topic")
    find.add_argument("query")
    find.add_argument("--limit", type=int, default=10)
    find.add_argument("--any-licence", action="store_true",
                      help="include standard-licence videos (need permission to clip)")

    agent = commands.add_parser(
        "agent", help="scout a Creative Commons video and clip it, unattended"
    )
    agent.add_argument("query")
    agent.add_argument("--max-source-minutes", type=float, default=30)
    _render_options(agent)

    commands.add_parser("doctor", help="check the setup")
    return parser


def options_from(args: argparse.Namespace) -> pipeline.Options:
    if args.clips < 1 or not 5 <= args.min_len <= args.max_len <= 180:
        raise ValueError("Use --clips >= 1 and clip lengths between 5 and 180 seconds.")
    return pipeline.Options(
        clips=args.clips,
        min_len=args.min_len,
        max_len=args.max_len,
        layout=args.layout,
        broll=not args.no_broll,
        hook=not args.no_hook,
        model=args.model,
        non_english_model=args.non_english_model,
        language=args.language,
        rights=getattr(args, "rights", None),
        use_llm=not args.no_llm,
    )


def _finish(page, open_it: bool) -> None:
    print(f"\nReview your clips: {page}")
    if open_it:
        webbrowser.open(page.as_uri())


def cmd_scout(args) -> int:
    results = scout.scout(args.query, args.limit, cc_only=not args.any_licence)
    if not results:
        print("No videos found. Try a broader topic.")
        return 1
    print(f"{'views':>11}  {'length':>6}  url / title")
    for found in results:
        minutes, seconds = divmod(int(found.duration), 60)
        print(f"{found.views:>11,}  {minutes:>3}:{seconds:02d}  {found.url}\n{'':21}{found.title}")
    return 0


def cmd_agent(args) -> int:
    from yt_dlp.utils import DownloadError

    options = options_from(args)
    print(f"Scouting Creative Commons videos for '{args.query}'")
    results = scout.scout(
        args.query, limit=15, cc_only=True,
        min_seconds=max(60, options.min_len), max_seconds=args.max_source_minutes * 60,
    )
    done = pipeline.processed_ids(config.home())
    for found in results:
        if found.id in done:
            continue
        print(f"\nPicked: {found.title} ({found.views:,} views)\n{found.url}")
        try:
            _finish(pipeline.run(found.url, options), args.open)
            return 0
        except (RightsError, ValueError, DownloadError) as error:
            print(f"Skipping: {error}")
    print("Nothing new to clip for this topic.")
    return 1


def cmd_doctor() -> int:
    import subprocess

    import faster_whisper
    import yt_dlp.version

    ffmpeg = config.ffmpeg_exe()
    version = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True).stdout
    filters = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True)
    has_ass = any(line.split()[1:2] == ["ass"] for line in filters.stdout.splitlines())
    model = LLM.from_env()
    runtimes = ", ".join(config.js_runtimes())
    rows = [
        ("FFmpeg", f"{version.split(chr(10))[0][:60]} | captions: {'ok' if has_ass else 'NO'}"),
        ("Whisper", f"faster-whisper {faster_whisper.__version__}"),
        ("yt-dlp", f"{yt_dlp.version.__version__} | JavaScript runtime: {runtimes}"),
        ("LLM", f"{model.name} ({model.model})" if model else "none: local scoring"),
        ("Stock video", "Pexels" if os.environ.get("PEXELS_API_KEY")
         else "Wikimedia Commons photos"),
        ("Your B-roll", str(config.broll_library())),
        ("Runs folder", str(config.home())),
    ]
    for name, value in rows:
        print(f"{name:<12} {value}")
    return 0 if has_ass else 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    config.load_env()
    args = build_parser().parse_args(argv)
    try:
        if args.command == "doctor":
            return cmd_doctor()
        if args.command == "scout":
            return cmd_scout(args)
        if args.command == "agent":
            return cmd_agent(args)
        _finish(pipeline.run(args.source, options_from(args)), args.open)
        return 0
    except RightsError as error:
        sys.stdout.flush()
        print(f"Not allowed: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception as error:  # one readable line instead of a traceback
        if os.environ.get("CHIPPER_DEBUG"):
            raise
        print(f"Error: {error}", file=sys.stderr)
        return 1
