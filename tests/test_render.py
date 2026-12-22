"""Renders real video with the bundled FFmpeg from a synthetic source (no network)."""

import subprocess

import numpy as np
import pytest

from chipper.broll import Asset, Cue
from chipper.captions import build_ass
from chipper.config import ffmpeg_exe
from chipper.media import probe, run_ffmpeg
from chipper.render import build_args, render
from chipper.transcribe import Word, load_audio

pytestmark = pytest.mark.render


def frame(path, at):
    raw = subprocess.run(
        [ffmpeg_exe(), "-loglevel", "error", "-ss", str(at), "-i", str(path),
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(1920, 1080, 3).astype(int)


def yellow_pixels(image):
    band = image[1150:1500]
    return int(((band[..., 0] > 200) & (band[..., 1] > 170) & (band[..., 2] < 90)).sum())


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    folder = tmp_path_factory.mktemp("media")
    # Left half green, right half grey, so the face crop position is visible.
    run_ffmpeg([
        "-f", "lavfi", "-i", "color=c=gray:s=1280x720:r=30,drawbox=w=640:h=720:c=green:t=fill",
        "-f", "lavfi", "-i", "sine=frequency=300:sample_rate=48000",
        "-t", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        str(folder / "source.mp4"),
    ])
    run_ffmpeg(["-f", "lavfi", "-i", "color=c=red:s=1600x1200", "-frames:v", "1",
                str(folder / "photo.jpg")])
    run_ffmpeg(["-f", "lavfi", "-i", "color=c=blue:s=640x360:r=25", "-t", "0.6",
                "-pix_fmt", "yuv420p", str(folder / "footage.mp4")])
    return folder


@pytest.mark.parametrize("layout,face_x", [("face", 0.25), ("blur", None), ("center", None)])
def test_clip_has_captions_broll_and_audio(media, tmp_path, layout, face_x):
    words = [Word(0.5, 1.5, "hello"), Word(1.5, 2.0, "world")]
    (tmp_path / "captions.ass").write_text(build_ass(words, 0, 6, hook="Watch"), encoding="utf-8")
    cutaways = [
        (Cue(2.5, 3.5, "q", "w"), Asset(str(media / "photo.jpg"), "image", "c")),
        (Cue(4.0, 5.5, "q", "w"), Asset(str(media / "footage.mp4"), "video", "c")),
    ]
    output = tmp_path / "clip.mp4"

    render(build_args(str(media / "source.mp4"), 0, 6, layout, face_x, cutaways,
                      "captions.ass", str(output)), tmp_path)

    info = probe(output)
    assert (info.width, info.height, info.has_audio) == (1080, 1920, True)
    assert info.duration == pytest.approx(6, abs=0.2)
    assert yellow_pixels(frame(output, 1.0)) > 500  # highlighted word
    assert yellow_pixels(frame(output, 3.0)) == 0  # no caption while nobody speaks
    r, g, b = frame(output, 3.0)[960, 540]
    assert r > 200 and g < 60 and b < 60  # photo cutaway
    r, g, b = frame(output, 5.2)[960, 540]
    assert b > 200 and r < 60  # short footage loops for the whole cue
    if layout == "face":
        r, g, b = frame(output, 1.0)[800, 540]  # clear of the title box and captions
        assert g > r + 60  # cropped to the left (green) side where the "face" is


def test_audio_is_decoded_at_whisper_sample_rate(media):
    assert len(load_audio(media / "source.mp4")) == pytest.approx(6 * 16000, abs=1600)
