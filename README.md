# AI Video Pipeline

Fully free AI video creation — script → images → voiceover → MP4.

| Component | Tool | Cost |
|---|---|---|
| Script | Groq (Llama 3.1 8B) | Free |
| Images | DuckDuckGo search | Free |
| Voiceover | Edge-TTS | Free |
| Video | MoviePy + FFmpeg | Free |

---

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) installed
- FFmpeg installed on your system
- A free [Groq API key](https://console.groq.com)

---

## Install FFmpeg (one-time)

**Windows:**
```
winget install Gyan.FFmpeg
```

**macOS:**
```
brew install ffmpeg
```

**Ubuntu/Debian:**
```
sudo apt install ffmpeg
```

---

## Setup

```bash
# 1. Clone or download this project
cd ai-video-pipeline

# 2. Install dependencies with uv
uv sync

# 3. Add your Groq API key
# Edit .env and replace: your_groq_api_key_here
# Get a free key at https://console.groq.com
```

---

## Run

```bash
# Pass topic directly
uv run main.py "The history of the internet"

# Or run interactively (it will ask you)
uv run main.py
```

Your video will be saved to `outputs/video/`.

---

## Tips

- Videos are 720p, ~60-90 seconds
- Images are cached — re-running the same topic skips downloads
- Change the TTS voice in `src/audio_gen.py` (VOICE variable)
- Change the Groq model in `src/script_gen.py` — `llama-3.3-70b-versatile` gives better scripts but is slower
- Topics with clear visual subjects work best (nature, science, history, cities)