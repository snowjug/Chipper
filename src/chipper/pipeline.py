"""Run the whole agent: rights, listen, pick, edit, caption, B-roll, review page."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import broll, ingest, llm, moments, review
from .captions import build_ass
from .config import home
from .reframe import choose_layout, face_position
from .render import build_args, render
from .transcribe import STRONG_MODEL, load_audio, transcribe


@dataclass
class Options:
    clips: int = 3
    min_len: float = 20.0
    max_len: float = 45.0
    layout: str = "auto"
    broll: bool = True
    hook: bool = True
    model: str = "small"
    non_english_model: str = STRONG_MODEL
    language: str | None = None
    rights: str | None = None
    use_llm: bool = True


def processed_ids(runs: Path) -> set[str]:
    ids = set()
    for info in runs.glob("*/info.json"):
        if (info.parent / "review.html").exists():
            ids.add(json.loads(info.read_text(encoding="utf-8")).get("id"))
    return ids


def pick(source, words, audio, options: Options, log) -> list[moments.Moment]:
    ranked = moments.rank(
        words, audio, source.duration, source.heatmap, options.min_len, options.max_len
    )
    chosen = moments.non_overlapping(ranked, options.clips)
    model = llm.LLM.from_env() if options.use_llm else None
    if model:
        try:
            chosen = llm.refine(model, ranked, options.clips, source.title)
            log(f"    ranked with {model.name} ({model.model})")
        except Exception as error:  # any provider problem falls back to local scores
            log(f"    {model.name} ranking failed, using local scores: {error}")
    return chosen


def title_from(moment: moments.Moment) -> str:
    first = moments.sentences(moment.words)[0].text.strip(" \"'")
    return first if len(first) <= 70 else first[:67].rsplit(" ", 1)[0] + "..."


def echo(message: str) -> None:
    print(message, flush=True)  # progress must show up even when output is piped


def run(value: str, options: Options, log=echo) -> Path:
    runs = home()
    runs.mkdir(parents=True, exist_ok=True)

    log("1/4 Checking rights and loading the video")
    source = ingest.load(value, runs, options.rights)
    log(f"    {source.title} | {source.duration:.0f}s | {source.rights}")
    run_dir = Path(source.run_dir)

    log("2/4 Transcribing (first run downloads the models; non-English speech is slower)")
    audio = load_audio(source.path)
    words, spans = transcribe(
        audio,
        options.model,
        options.language,
        cache=run_dir / "transcript.json",
        non_english_model=options.non_english_model,
    )
    if not words:
        raise ValueError("No speech found, so there is nothing to clip.")
    languages = ", ".join(dict.fromkeys(spoken for _, _, spoken in spans))
    log(f"    {len(words)} words ({languages})")

    log("3/4 Picking moments")
    chosen = pick(source, words, audio, options, log)

    log(f"4/4 Rendering {len(chosen)} clip(s)")
    clips_dir = run_dir / "clips"
    clips_dir.mkdir(exist_ok=True)
    for old in clips_dir.glob("*.mp4"):
        old.unlink()

    licensed = source.license and source.uploader
    credit = f"Video: {source.uploader} (CC BY)" if licensed else ""
    sources = broll.providers()
    results = []
    for number, moment in enumerate(chosen, start=1):
        name = f"{number:02d}"
        face_x = None
        if options.layout in ("auto", "face"):
            face_x = face_position(Path(source.path), moment.start, moment.end)
        layout = choose_layout(options.layout, source.width, source.height, face_x)

        cues = []
        if options.broll:
            cues = broll.plan(moment.words, moment.start, moment.end, moment.broll)
        cutaways = broll.fetch(cues, sources, log) if cues else []

        work = run_dir / "work" / name
        work.mkdir(parents=True, exist_ok=True)
        ass = build_ass(
            moment.words,
            moment.start,
            moment.duration,
            hook=moment.hook if options.hook else "",
            credit=credit,
        )
        (work / "captions.ass").write_text(ass, encoding="utf-8")
        output = clips_dir / f"{name}.mp4"
        render(
            build_args(
                source.path, moment.start, moment.end, layout, face_x,
                cutaways, "captions.ass", str(output),
            ),
            work,
        )

        clip = {
            "file": output.name,
            "title": moment.title or title_from(moment),
            "hook": moment.hook,
            "hashtags": moment.hashtags or ["#shorts"],
            "start": moment.start,
            "end": moment.end,
            "score": moment.score,
            "signals": moment.signals,
            "layout": layout,
            "transcript": moment.text,
            "broll": [{"at": c.start, "word": c.word, "query": c.query} for c, _ in cutaways],
            "broll_credits": [asset.credit for _, asset in cutaways],
        }
        clip["description"] = review.description(source, clip)
        results.append(clip)
        seen = ", ".join(c["word"] for c in clip["broll"]) or "none"
        log(f"    {output.name}: {moment.duration:.0f}s, {layout}, B-roll: {seen}")

    return review.write_page(run_dir, source, results)
