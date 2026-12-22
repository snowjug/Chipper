import numpy as np
import pytest

from chipper import broll, captions, cli, llm, moments, reframe, review, rights, scout, transcribe
from chipper.ingest import Source
from chipper.transcribe import SAMPLE_RATE, Word


def say(text, start, seconds_per_word=0.4):
    return [
        Word(start + i * seconds_per_word, start + (i + 1) * seconds_per_word, word)
        for i, word in enumerate(text.split())
    ]


def test_only_reusable_or_permitted_videos_pass_the_gate():
    cc = "Creative Commons Attribution license (reuse allowed)"
    assert "credit" in rights.check_rights(is_url=True, license_name=cc, permission=None)
    for licence in (None, "Standard YouTube License", "Creative Commons BY-NC"):
        with pytest.raises(rights.RightsError):
            rights.check_rights(is_url=True, license_name=licence, permission="  ")
    note = rights.check_rights(is_url=True, license_name=None, permission="campaign 42")
    assert "campaign 42" in note


def test_the_loud_hook_beats_filler_and_clips_do_not_overlap():
    words = say("and then we went over to that place and did some of the usual things.", 0)
    words += say("Why did nobody ever tell you the craziest secret about the deep ocean?", 10)
    words += say("so anyway that is more or less how the rest of the day went for us.", 20)
    audio = np.full(30 * SAMPLE_RATE, 0.02, dtype=np.float32)
    audio[10 * SAMPLE_RATE : 16 * SAMPLE_RATE] = 0.4

    ranked = moments.rank(words, audio, duration=30, min_len=4, max_len=9)

    assert ranked[0].words[0].text == "Why"
    chosen = moments.non_overlapping(ranked, 3)
    assert all(not moments.overlaps(a, b) for a in chosen for b in chosen if a is not b)


def test_most_replayed_ignores_the_intro_spike():
    heatmap = [
        {"start_time": i, "end_time": i + 1, "value": 1.0 if i < 5 else 0.1} for i in range(100)
    ]
    for point in heatmap[50:55]:
        point["value"] = 0.9
    replay = moments.Replay(heatmap, duration=100)
    assert replay.score(50, 55) > replay.score(0, 5) + 1


def test_captions_highlight_one_word_at_a_time_without_overlaps():
    words = say("this {is} a really quite long sentence, right? yes", 5.0)
    events = captions.caption_events(words, clip_start=5.0, duration=4.0)

    spans = [event.split(",")[1:3] for event in events]
    for (_, end), (next_start, _) in zip(spans, spans[1:], strict=False):
        assert end <= next_start
    assert all(event.count(captions.HIGHLIGHT) == 1 for event in events)
    assert "{IS}" not in "".join(events) and "(IS)" in "".join(events)
    assert all(len(group) <= 3 for group in captions.group_words(words))


def test_broll_keeps_the_opening_on_the_speaker_and_spaces_cutaways():
    words = [Word(t, t + 0.3, w) for t, w in [(0.5, "Rocket"), (4, "moons."), (5, "ocean"),
                                               (12, "पानी।"), (19.5, "dog")]]
    cues = broll.plan(words, 0, 20, ideas=[("पानी", "monsoon rain")])

    assert [c.word for c in cues] == ["moon", "पानी"]  # too early, too close, too late
    assert cues[1].query == "monsoon rain"


def test_mixed_language_videos_are_split_into_spans():
    audio = np.zeros(150 * SAMPLE_RATE, dtype=np.float32)
    audio[30 * SAMPLE_RATE : 60 * SAMPLE_RATE] = -1  # music: an unsure guess
    audio[90 * SAMPLE_RATE :] = 1  # the "English" part

    def detect(part):
        mean = part.mean()
        return ("en", 0.9) if mean > 0.5 else ("cy", 0.2) if mean < 0 else ("hi", 0.9)

    spans = transcribe.language_spans(audio, detect)

    assert spans == [(0.0, 90.0, "hi"), (90.0, 150.0, "en")]


def test_face_crop_only_when_the_face_stays_put():
    assert reframe.steady_position([0.3, 0.31, 0.29, 0.33], needed=3) == pytest.approx(0.305)
    assert reframe.steady_position([0.56, 0.3, 0.71, 0.44, 0.28, 0.69], needed=3) is None


def page(title, licence, width=2000, mime="image/jpeg", index=0):
    return {
        "title": f"File:{title}",
        "index": index,
        "imageinfo": [{
            "width": width, "height": 1500, "mime": mime,
            "thumburl": f"https://img/{title}", "descriptionurl": f"https://page/{title}",
            "extmetadata": {"LicenseShortName": {"value": licence},
                            "Artist": {"value": "<a>Ada</a>"}},
        }],
    }


def test_commons_only_offers_freely_licensed_photos():
    pages = [
        page("Ocean_waves.jpg", "CC BY 4.0", index=2),
        page("Sea.jpg", "CC0", index=1),
        page("Surf.jpg", "CC BY-SA 4.0"),
        page("Tide.jpg", "CC BY-NC 2.0"),
        page("Ocean_map.jpg", "Public domain"),
        page("Small.jpg", "CC0", width=300),
    ]
    found = broll.commons_candidates(pages)
    assert [url for url, _ in found] == ["https://img/Sea.jpg", "https://img/Ocean_waves.jpg"]
    assert found[1][1].startswith("Ada (CC BY 4.0)")


def test_commons_retries_when_search_is_busy(monkeypatch, tmp_path):
    replies = [{"error": {"info": "Search is currently too busy."}}] * 2
    replies.append({"query": {"pages": {"1": page("Sea.jpg", "CC0")}}})

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return replies.pop(0)

    monkeypatch.setattr(broll.requests, "get", lambda *a, **k: Reply())
    monkeypatch.setattr(broll.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(broll, "_cached_download", lambda url, suffix: tmp_path / "sea.jpg")

    asset = broll.Commons().find(broll.Cue(3, 5, "ocean waves", "ocean"), set())
    assert asset.kind == "image" and not replies


def test_llm_picks_are_validated_and_topped_up():
    ranked = [
        moments.Moment(start, start + 10, say(f"clip {start}.", start), score=-start)
        for start in (0, 20, 40)
    ]
    reply = llm.parse_json(
        'Sure! {"picks":[{"id":99},{"id":2,"title":"Best","broll":[{"word":"x","query":"y"}]}]}'
    )
    chosen = llm.apply_picks(reply, ranked, ranked, count=2)

    assert [m.start for m in chosen] == [40, 0]
    assert chosen[0].title == "Best" and chosen[0].broll == [("x", "y")]


def test_description_credits_creative_commons_sources():
    source = Source("id", "Talk", "p", "r", "rights", uploader="Ada", url="https://y/1",
                    license="Creative Commons Attribution license (reuse allowed)")
    text = review.description(
        source, {"title": "T", "hashtags": ["#a"], "broll_credits": ["Bo (CC BY 2.0)"]}
    )
    for expected in ("Ada", "https://y/1", review.CC_BY_URL, "Bo (CC BY 2.0)"):
        assert expected in text


def test_scout_keeps_finished_videos_of_a_usable_length_by_views():
    entries = [
        {"id": "short", "duration": 30, "view_count": 999},
        {"id": "live", "duration": 600, "view_count": 999, "live_status": "is_live"},
        {"id": "b", "duration": 600, "view_count": 5},
        {"id": "a", "duration": 700, "view_count": 50},
    ]
    assert [f.id for f in scout.rank(entries, 60, 3600)] == ["a", "b"]


def test_cli_rejects_impossible_clip_lengths():
    args = cli.build_parser().parse_args(["run", "x.mp4", "--min", "60", "--max", "30"])
    with pytest.raises(ValueError):
        cli.options_from(args)
