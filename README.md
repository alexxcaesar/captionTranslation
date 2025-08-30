# 🎬 Caption Translation & Burn-in

Transcribe audio from an MP4 with Whisper (🤗 Transformers), optionally translate lines (default JA→ZH), and export SRT files. Use `merge_srt.py` to mux soft subtitles or burn them into the video.

![status](https://img.shields.io/badge/FFmpeg-required-blue) ![gpu](https://img.shields.io/badge/GPU-recommended-orange) ![hf](https://img.shields.io/badge/Transformers-Whisper-success)

English | [简体中文](README_zh.md)

---

## Table of Contents
- Features
- Requirements
- Files
- Quick Start
- Typical Workflow (Transcribe/Translate/Burn-in)
- CLI
- Customize Translation Model
- Troubleshooting
- Acknowledgements

---

## ✨ Features
- Whisper transcription: `openai/whisper-large-v3-turbo` extracts audio from MP4 and writes SRT.
- Optional one-switch translation: default Japanese → Chinese, line-by-line, outputs a second SRT.
- Separate burn-in step: use `merge_srt.py` to add soft-subs or hard-burn subtitles.
- Minimal CLI: simple, composable pipeline.

## 🧩 Requirements
- System tool: ffmpeg installed and on PATH (Linux)
  - `sudo apt-get install -y ffmpeg`
- Hardware: NVIDIA GPU + CUDA recommended (large Whisper models are heavy; CPU is slow)
- Python packages (via pip):
  - transformers
  - torch (CUDA build recommended)
  - librosa
  - tqdm

> Tip: a `requirements.txt` is provided for one-shot install.

## 📁 Files
- `demo.py`: CLI for transcription and optional translation; contains the `CaptionTranslator` class.
- `merge_srt.py`: mux SRT as soft-sub or burn subtitles into MP4.
- `requirements.txt`: Python dependencies.
- `README.md`: this document.

## 🚀 Quick Start
1) Install system dependency (media processing)
   - Linux: `sudo apt-get install -y ffmpeg`
2) Install Python deps
   - `pip install -r requirements.txt`
3) Transcribe (original SRT only)
   - `python demo.py /path/to/video.mp4`

Output: `/path/to/video_original.srt`

## 🔁 Typical Workflow (Transcribe / Translate / Burn-in)
1) Transcribe (no translation)
   - `python demo.py /path/to/video.mp4`
   - Produces: `/path/to/video_original.srt`

2) Transcribe + translate (default JA→ZH)
   - `python demo.py /path/to/video.mp4 -t`
   - Produces:
     - Original: `/path/to/video_original.srt`
     - Translated: `/path/to/video_translated.srt`

3) Burn-in subtitles (separate step)
   - Burn translated SRT:
     - `python merge_srt.py /path/to/video.mp4 /path/to/video_translated.srt -o /path/to/output.burned.mp4 --burn-in`
   - If no translation, burn original SRT:
     - `python merge_srt.py /path/to/video.mp4 /path/to/video_original.srt -o /path/to/output.burned.mp4 --burn-in`

4) Recommended: translate with an external LLM (higher quality)
   - Flow: transcribe → upload `video_original.srt` to your LLM (e.g., Gemini 2.5 Pro) → save locally → run step 3 to burn-in.

## 🛠 CLI
- Usage:
  - `python demo.py MP4_PATH [options]`

Options:
- `-t, --use-translator` Enable translation (uses prompt `"<-ja2zh-> {text}"` for model `larryvrh/mt5-translation-ja_zh` by default).

Note: `demo.py` does not handle burn-in. Use `merge_srt.py` to mux/burn subtitles.

## 🔧 Customize Translation Model
- The default prompt is `"<-ja2zh-> {text}"` tailored for `larryvrh/mt5-translation-ja_zh` (JA→ZH).
- If you switch models or language pairs, adjust `CaptionTranslator.translate()` in `demo.py` accordingly.

## ⚠️ Troubleshooting
- Missing ffmpeg: install it and ensure it is on PATH.
- No CUDA: Transformers will fall back to CPU which is slow for large Whisper models.
- OOM errors: try a smaller Whisper model or reduce the context/chunk size.
- Soft-sub only (no burn-in):
  - `python merge_srt.py input.mp4 subs.srt -o out.with-subs.mp4`

## 🙏 Acknowledgements
- Transcription model: `openai/whisper-large-v3-turbo`
- Default translation model: `larryvrh/mt5-translation-ja_zh`

— A tiny, composable tool for subtitle transcription and burn-in.
