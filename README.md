<a id="readme-top"></a>

<div align="center">

<img src="docs/assets/banner.svg" alt="Chipper: find the moment, cut it, caption it, B-roll it. Long video in, ready-to-post vertical Shorts out." width="100%">

<br>

### Long video &nbsp;→&nbsp; find the moment &nbsp;→&nbsp; captions + B-roll &nbsp;→&nbsp; ready-to-post Short

**An AI clipping agent that does the boring editing for you.**<br>
Give it a video (or a topic to scout). It picks the moments worth watching, cuts them to 9:16, burns in word-by-word captions, drops in B-roll, and hands you a review page. You decide what gets posted.

<br>

<img alt="Status: working prototype" src="https://img.shields.io/badge/STATUS-WORKING_PROTOTYPE-F59E0B?style=for-the-badge&labelColor=0A1019">
<img alt="Rights first" src="https://img.shields.io/badge/RIGHTS-CHECKED_FIRST-10B981?style=for-the-badge&labelColor=0A1019">
<img alt="No API key needed" src="https://img.shields.io/badge/API_KEYS-OPTIONAL-8B5CF6?style=for-the-badge&labelColor=0A1019">
<a href="https://github.com/snowjug/Chipper/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/snowjug/Chipper/actions/workflows/ci.yml/badge.svg"></a>

<br><br>

<img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
<img alt="FFmpeg" src="https://img.shields.io/badge/FFmpeg-rendering-007808?style=flat-square&logo=ffmpeg&logoColor=white">
<img alt="faster-whisper" src="https://img.shields.io/badge/faster--whisper-captions-10A37F?style=flat-square">
<img alt="yt-dlp" src="https://img.shields.io/badge/yt--dlp-discovery-FF0000?style=flat-square&logo=youtube&logoColor=white">
<img alt="OpenCV" src="https://img.shields.io/badge/OpenCV-face_framing-5C3EE8?style=flat-square&logo=opencv&logoColor=white">
<img alt="Wikimedia Commons" src="https://img.shields.io/badge/Wikimedia_Commons-free_B--roll-006699?style=flat-square&logo=wikimediacommons&logoColor=white">
<img alt="Groq and Gemini optional" src="https://img.shields.io/badge/Groq_%2F_Gemini-optional-F55036?style=flat-square">
<img alt="GitHub Copilot" src="https://img.shields.io/badge/GitHub_Copilot-dev_assistant-000000?style=flat-square&logo=githubcopilot&logoColor=white">

<br><br>

[Overview](#overview) &nbsp;·&nbsp; [What comes out](#output) &nbsp;·&nbsp; [The agent](#agent) &nbsp;·&nbsp; [Architecture](#architecture) &nbsp;·&nbsp; [Picking moments](#moments) &nbsp;·&nbsp; [B-roll](#broll) &nbsp;·&nbsp; [Rights](#rights) &nbsp;·&nbsp; [Getting started](#start) &nbsp;·&nbsp; [Roadmap](#roadmap)

</div>

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="overview"></a>

## ✨ Overview

Clipping one good moment by hand takes scrubbing, cropping, typing captions and hunting for cutaways. **Chipper** does that loop end to end and leaves the only human job that matters: watching the result and saying yes or no.

<div align="center">

| 🎯 **Picks** | ✂️ **9:16** | 💬 **Word by word** | 🎞️ **Auto B-roll** | 🔑 **0 keys** |
|:---:|:---:|:---:|:---:|:---:|
| moments from audio,<br>hooks and replay data | framed on the<br>speaker's face | captions in English,<br>Hindi and more | free, licensed<br>footage and photos | needed to run;<br>LLM and Pexels optional |

</div>

| | By hand | **Chipper** |
|---|---|---|
| **Finding the moment** | Scrub the whole video | Scores every window: loudness, hooks, pacing, YouTube's "most replayed" graph |
| **Vertical crop** | Keyframe the face | Crops to the speaker's face; shows the whole frame when one crop will not do |
| **Captions** | Type, time, style | Whisper word timestamps, highlighted as they are spoken |
| **B-roll** | Search stock sites | Picks visual words, fetches licensed media, records the credit |
| **Rights** | Easy to forget | Checked before anything is downloaded |

> [!NOTE]
> **Status: working prototype.** The whole chain runs from a single command and is covered by tests in CI. Titles are basic without an LLM key, and you should always watch a clip before posting it.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="output"></a>

## 🎬 What comes out

<div align="center">

<img src="docs/assets/sample.jpg" alt="Four frames from real Chipper clips: highlighted captions over the Moon, a water-drop cutaway, a lunar-crater cutaway and the original footage" width="100%">

<sub>Real output, made with no API keys. Source: <a href="https://www.youtube.com/watch?v=xVC6PeUr_T8">NASA Science</a> (CC BY). Cutaways from Wikimedia Commons: <a href="https://commons.wikimedia.org/wiki/File:Water_drop_001.jpg">water drop</a> by José Manuel Suárez (<a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>), <a href="https://commons.wikimedia.org/wiki/File:LRO_Tycho_Central_Peak.jpg">lunar crater</a> by NASA/GSFC/Arizona State University (public domain).</sub>

</div>

Each run writes a folder with the clips, a `clips.json`, and a `review.html` where you watch each clip, see why it was chosen and copy its description (with credits).

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="agent"></a>

## 🤖 Meet the agent

One command runs a chain of small, checkable steps. Only the **Producer** ever talks to a language model, and only if you give it a key.

| Step | What it does |
|---|---|
| 🔭&nbsp;**Scout** | Finds popular videos for a topic, Creative Commons by default |
| 🛂&nbsp;**Gatekeeper** | Refuses to download anything without a reuse licence or your stated permission |
| 👂&nbsp;**Listener** | Detects the language every 30 seconds, transcribes with word timestamps and measures loudness |
| 🎬&nbsp;**Producer** | Scores candidate moments, optionally asks an LLM to rank them and write titles |
| ✂️&nbsp;**Editor** | Cuts, reframes to 1080×1920 and normalises audio |
| 💬&nbsp;**Captioner** | Animated captions with the spoken word highlighted |
| 🎞️&nbsp;**B-roll Director** | Chooses when to cut away, what to show, and keeps the attribution |
| 👀&nbsp;**You** | Watch the review page and post the ones you like |

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="architecture"></a>

## 🏗️ Architecture

```mermaid
flowchart TD
    T["Topic"] --> S["Scout<br/>popular videos"]
    U["URL or local file"] --> G
    S --> G{"Gatekeeper<br/>licence or permission?"}
    G -->|No| X["Stop and explain"]
    G -->|Yes| I["Download / read"]
    I --> L["Listener<br/>language + Whisper + loudness"]
    L --> P["Producer<br/>score moments"]
    P <-.-> LLM["Optional LLM<br/>Groq · Gemini · OpenAI-compatible"]
    P --> E["Editor<br/>cut + 9:16 frame"]
    P --> B["B-roll Director<br/>local · Pexels · Commons"]
    E --> R["FFmpeg render<br/>captions + B-roll"]
    B --> R
    R --> V["Review page<br/>you approve"]

    classDef core fill:#0A1019,stroke:#22D3EE,color:#F1F5F9
    classDef gate fill:#10342B,stroke:#10B981,color:#F1F5F9
    classDef stop fill:#351520,stroke:#F43F5E,color:#F1F5F9
    class T,U,S,I,L,P,E,B,R,LLM core
    class G,V gate
    class X stop
```

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="moments"></a>

## 🧠 How it picks a moment

Every sentence boundary can start a clip. Each candidate window gets a score from signals that are cheap, local and explainable:

| Signal | Why it matters |
|---|---|
| 🔥 **Most replayed** | YouTube's own graph of what viewers rewound to (when the video has one) |
| 🪝 **Hook** | The first line asks a question, makes a claim or names a number |
| 🔊 **Energy** | Louder than the rest of the video: reactions, laughter, hype |
| 🗣️ **Pacing** | Dense speech, no long dead air |
| 🎬 **Clean edges** | Starts and ends on sentence boundaries |
| 🤖 **LLM (optional)** | Re-ranks the best candidates and writes titles |

The score breakdown is shown on the review page, so you can see why each clip was chosen.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="broll"></a>

## 🎞️ Auto B-roll

When the speaker mentions something you can see (a rocket, money, the ocean), Chipper cuts away to it for a couple of seconds while the voice keeps going. At most four cutaways per clip, never in the first 2.5 seconds. The built-in word list covers English and some Hindi; with an LLM key the model suggests the cues.

| Source | Key needed | Licence |
|---|:---:|---|
| 📁 Your own `broll/` folder (file names are keywords) | No | Yours |
| 📷 [Pexels](https://www.pexels.com/api/) stock video | `PEXELS_API_KEY` | Free to use |
| 🌐 [Wikimedia Commons](https://commons.wikimedia.org/) photos | No | Public domain / CC0 / CC BY only, credit saved |

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="rights"></a>

## 🔒 Rights first

Clipping channels get struck when they re-upload footage they have no right to use. Chipper checks before it downloads:

- ✅ Videos published under **Creative Commons** are allowed, and the credit is written into each clip's description.
- ✅ Anything else needs `--rights "why you may use it"`, such as a paid clipping campaign or your own channel. The note is saved with the run and shown on the review page.
- ❌ Otherwise Chipper stops. The unattended `agent` command only ever takes Creative Commons videos.

> [!IMPORTANT]
> A licence or permission to reuse is not the same as ad money. YouTube's [reused content policy](https://support.google.com/youtube/answer/1311392) does not pay for clips without your own commentary or meaningful editing, even with permission. YouTube's [Terms of Service](https://www.youtube.com/t/terms) also restrict downloading, so for someone else's video, use the file the creator or campaign gives you when you can.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="start"></a>

## 🚀 Getting started

You need [uv](https://docs.astral.sh/uv/) (or Python 3.10+ with pip), and Node or Deno so `yt-dlp` can read YouTube. No FFmpeg install is needed: a bundled build is used.

```bash
git clone https://github.com/snowjug/Chipper.git
cd Chipper
uv sync                                   # or: pip install -e .

uv run chipper doctor                     # checks FFmpeg, Whisper, keys
uv run chipper scout "space exploration"  # popular Creative Commons videos
uv run chipper agent "space exploration"  # scout, pick, clip, caption, B-roll
uv run chipper run my-video.mp4 --clips 3 --open
uv run chipper run "https://youtu.be/VIDEO" --rights "Campaign X brief, approved"
```

Clips and the review page land in `~/chipper-runs/<video>/`. For LLM titles or Pexels video, copy [`.env.example`](.env.example) to `.env` and add a key.

| Option | Default | What it changes |
|---|---|---|
| `--clips` | 3 | How many clips |
| `--min` / `--max` | 20 / 45 s | Clip length |
| `--layout` | `auto` | `face`, `center` or `blur`; `auto` crops to a face only if it stays put |
| `--language` | detected | For example `en` or `hi` |
| `--model` | `small` | Whisper model for English and for spotting moments |
| `--non-english-model` | `large-v3-turbo` | Whisper model for other languages |
| `--no-broll` `--no-hook` `--no-llm` | off | Turn features off |
| `--open` | off | Open the review page when done |

> [!TIP]
> The first run downloads the Whisper models: under 600 MB for English, plus 1.6 GB for other languages. On a 4-core laptop without a usable GPU, two clips took about 3 minutes from a 4-minute English video and 5 minutes from a 3-minute Hindi one. There is one crop per clip, so if a video cuts between group shots, use `--layout blur`.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="develop"></a>

## 🛠️ Project layout

| Files in `src/chipper/` | Role |
|---|---|
| `cli.py`, `pipeline.py` | Commands, and the order of the steps |
| `scout.py`, `rights.py`, `ingest.py` | Find, check and load videos |
| `transcribe.py` | Language detection and word timestamps |
| `moments.py`, `llm.py` | Scoring, and the optional LLM ranking |
| `reframe.py`, `captions.py`, `broll.py`, `render.py` | The edit |
| `review.py` | Review page and descriptions |

`uv run pytest` checks the logic and renders real video from a synthetic source, without network access.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="roadmap"></a>

## 🧭 Roadmap

- [x] Scout popular videos, rights gate, URL and local file input
- [x] Language-aware transcription and moment scoring
- [x] 9:16 reframe and word-by-word captions
- [x] Automatic B-roll with credits
- [x] Review page
- [ ] Follow the speaker across camera cuts
- [ ] Scheduled daily runs
- [ ] Upload helper (manual approval first)

<p align="right"><a href="#readme-top">Back to top ↑</a></p>
