# 🎬 Caption Translation & Burn-in

将 MP4 中的音频提取并用 Whisper（🤗 Transformers）转写为字幕，支持可选翻译（默认日→中），导出 SRT；再用 `merge_srt.py` 将字幕软挂或烧录到视频中。

![status](https://img.shields.io/badge/FFmpeg-required-blue) ![gpu](https://img.shields.io/badge/GPU-recommended-orange) ![hf](https://img.shields.io/badge/Transformers-Whisper-success)

---

## 目录
- 功能亮点
- 环境与依赖
- 文件结构
- 快速开始
- 典型流程（转写/翻译/烧录）
- 命令行用法
- 自定义翻译模型
- 注意事项与排障
- 致谢

---

## ✨ 功能亮点
- Whisper 转写：使用 `openai/whisper-large-v3-turbo` 从 MP4 提取音频并转写为 SRT。
- 一键可选翻译：默认日文 → 中文，逐行翻译并输出第二份 SRT。
- 独立烧录步骤：用 `merge_srt.py` 软挂或“烧录”字幕到视频。
- 简洁 CLI：一步到位的命令行体验，易于组合流水线。

## 🧩 环境与依赖
- 系统工具：已安装并在 PATH 中的 ffmpeg（Linux 可执行）
  - `sudo apt-get install -y ffmpeg`
- 硬件建议：NVIDIA GPU + CUDA（Whisper 大模型较重，CPU 会很慢）
- Python 依赖（使用 pip 安装）：
  - transformers
  - torch（建议 CUDA 版本）
  - librosa
  - tqdm

> 提示：本仓库提供 `requirements.txt`，可一键安装所需 Python 包。

## 📁 文件结构
- `demo.py`：转写与（可选）翻译的 CLI，包含核心类 `CaptionTranslator`。
- `merge_srt.py`：将 SRT 软挂进 MP4 或直接烧录。
- `requirements.txt`：Python 依赖列表。
- `README.md`：当前文档。

## 🚀 快速开始
1) 安装系统依赖（用于音视频处理）
   - Linux：`sudo apt-get install -y ffmpeg`
2) 安装 Python 依赖
   - `pip install -r requirements.txt`
3) 运行转写（仅生成原文 SRT）
   - `python demo.py /path/to/video.mp4`

输出：`/path/to/video_original.srt`

## 🔁 典型流程（转写 / 翻译 / 烧录）
1) 转写（不翻译）
   - `python demo.py /path/to/video.mp4`
   - 产出：`/path/to/video_original.srt`

2) 转写 + 翻译（默认日→中）
   - `python demo.py /path/to/video.mp4 -t`
   - 产出：
     - 原文：`/path/to/video_original.srt`
     - 译文：`/path/to/video_translated.srt`

3) 烧录字幕（独立步骤）
   - 烧录译文 SRT：
     - `python merge_srt.py /path/to/video.mp4 /path/to/video_translated.srt -o /path/to/output.burned.mp4 --burn-in`
   - 若无翻译，烧录原文 SRT：
     - `python merge_srt.py /path/to/video.mp4 /path/to/video_original.srt -o /path/to/output.burned.mp4 --burn-in`

4) 推荐：用外部 LLM 翻译（质量更高）
   - 步骤：先转写 → 上传 `video_original.srt` 到你的 LLM（如 Gemini 2.5 Pro）翻译 → 下载保存 → 执行第 3 步烧录。

## 🛠 命令行用法
- 基本格式：
  - `python demo.py MP4_PATH [options]`

可用选项：
- `-t, --use-translator` 启用翻译（默认使用 `larryvrh/mt5-translation-ja_zh` 的提示词 `"<-ja2zh-> {text}"` 进行日→中翻译）。

注意：`demo.py` 不负责烧录，请使用 `merge_srt.py` 进行软挂/烧录。

## 🔧 自定义翻译模型
- 默认翻译提示词为 `"<-ja2zh-> {text}"`，适配 `larryvrh/mt5-translation-ja_zh`（日→中）。
- 如果你使用不同模型或语种方向，请修改 `demo.py` 中 `CaptionTranslator.translate()` 的提示词或调用方式。

## ⚠️ 注意事项与排障
- 未安装 ffmpeg：请安装并确保在 PATH 中。
- 无 CUDA 环境：Transformers 会回退至 CPU，速度会很慢（尤其是大模型）。
- 显存不足（OOM）：尝试更小的 Whisper 模型，或降低上下文窗口/分段策略。
- 只想软挂、不烧录：
  - `python merge_srt.py input.mp4 subs.srt -o out.with-subs.mp4`

## 🙏 致谢
- 语音转写模型：`openai/whisper-large-v3-turbo`
- 翻译模型（默认）：`larryvrh/mt5-translation-ja_zh`

—— 轻量上手、按需组合的字幕转写与烧录小工具。
