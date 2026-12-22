<a id="readme-top"></a>

<div align="center">

<img src="docs/assets/banner.svg" alt="Chipper: find the moment, cut it, caption it, B-roll it. Long video in, ready-to-post vertical Shorts out." width="100%">

<br>

### Long video &nbsp;→&nbsp; find the moment &nbsp;→&nbsp; captions + B-roll &nbsp;→&nbsp; ready-to-post Short

**An AI clipping agent that does the boring editing for you.**<br>
Give it a video (or a topic to scout). It picks the moments worth watching, cuts them to 9:16, burns in word-by-word captions, drops in B-roll, and hands you a review page. You decide what gets posted.

<br>

<img alt="Status: in development" src="https://img.shields.io/badge/STATUS-IN_DEVELOPMENT-F59E0B?style=for-the-badge&labelColor=0A1019">
<img alt="Rights first" src="https://img.shields.io/badge/RIGHTS-CHECKED_FIRST-10B981?style=for-the-badge&labelColor=0A1019">
<img alt="No API key needed" src="https://img.shields.io/badge/API_KEYS-OPTIONAL-8B5CF6?style=for-the-badge&labelColor=0A1019">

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

[Overview](#overview) &nbsp;·&nbsp; [The agent](#agent) &nbsp;·&nbsp; [Architecture](#architecture) &nbsp;·&nbsp; [Picking moments](#moments) &nbsp;·&nbsp; [B-roll](#broll) &nbsp;·&nbsp; [Rights](#rights) &nbsp;·&nbsp; [Getting started](#start) &nbsp;·&nbsp; [Roadmap](#roadmap)

</div>

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="overview"></a>

## ✨ Overview

Clipping one good moment by hand takes scrubbing, cropping, typing captions and hunting for cutaways. **Chipper** does that loop end to end and leaves the only human job that matters: watching the result and saying yes or no.

<div align="center">

| 🎯 **Picks** | ✂️ **9:16** | 💬 **Word by word** | 🎞️ **Auto B-roll** | 🔑 **0 keys** |
|:---:|:---:|:---:|:---:|:---:|
| moments from audio,<br>hooks and replay data | framed on the<br>speaker's face | animated captions<br>burned in | free, licensed<br>footage and photos | needed to run;<br>LLM and Pexels optional |

</div>

| | By hand | **Chipper** |
|---|---|---|
| **Finding the moment** | Scrub the whole video | Scores every window: loudness, hooks, pacing, YouTube's "most replayed" graph |
| **Vertical crop** | Keyframe the face | Face-aware crop, or blurred-background layout for gameplay |
| **Captions** | Type, time, style | Whisper word timestamps, highlighted as they are spoken |
| **B-roll** | Search stock sites | Picks visual words, fetches licensed media, records the credit |
| **Rights** | Easy to forget | Checked before anything is downloaded |

> [!NOTE]
> **Status: in development.** This README describes what Chipper is being built to do. The [roadmap](#roadmap) marks what works today.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="agent"></a>

## 🤖 Meet the agent

One command runs a chain of small, checkable steps. Only the **Producer** ever talks to a language model, and only if you give it a key.

| Step | What it does |
|---|---|
| 🔭&nbsp;**Scout** | Finds popular videos for a topic, Creative Commons by default |
| 🛂&nbsp;**Gatekeeper** | Refuses to download anything without a reuse licence or your stated permission |
| 👂&nbsp;**Listener** | Transcribes with word-level timestamps and measures loudness |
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
    I --> L["Listener<br/>Whisper + loudness"]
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

When the speaker mentions something you can see (a rocket, money, the ocean), Chipper cuts away to it for a couple of seconds while the voice keeps going.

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
- ✅ Anything else needs `--rights "why you may use it"`, such as a paid clipping campaign or your own channel. The note is saved with every clip.
- ❌ Otherwise Chipper stops.

> [!IMPORTANT]
> A licence or permission to reuse is not the same as ad money. YouTube's [reused content policy](https://support.google.com/youtube/answer/1311392) does not pay for clips without your own commentary or meaningful editing, even with permission.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="start"></a>

## 🚀 Getting started

```bash
git clone https://github.com/snowjug/Chipper.git
cd Chipper
uv sync                                   # or: pip install -e .

uv run chipper doctor                     # checks FFmpeg, Whisper, keys
uv run chipper scout "space exploration"  # popular Creative Commons videos
uv run chipper agent "space exploration"  # scout, pick, clip, caption, B-roll
uv run chipper run my-video.mp4 --clips 3
uv run chipper run "https://youtu.be/VIDEO" --rights "Campaign X brief, approved"
```

No FFmpeg install is needed: a bundled build is used.

<img src="docs/assets/divider.svg" alt="" width="100%">

<a id="roadmap"></a>

## 🧭 Roadmap

- [x] Design, pipeline and rights rules
- [ ] Ingest: scout, rights gate, download and local files
- [ ] Transcribe and pick moments
- [ ] Vertical reframe and word-by-word captions
- [ ] Automatic B-roll
- [ ] Review page
- [ ] Scheduled daily runs
- [ ] Upload helper (manual approval first)

<p align="right"><a href="#readme-top">Back to top ↑</a></p>
