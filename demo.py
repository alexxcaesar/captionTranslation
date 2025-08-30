from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Tuple, Union

import torch
import librosa
from tqdm import tqdm
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline


class CaptionTranslator:
	"""
	End-to-end helper for extracting audio from MP4, transcribing with Whisper,
	optionally translating lines, saving SRT files, and (optionally) burning
	subtitles into the video via ffmpeg.
	"""

	def __init__(self, use_translator: bool = False, translator_model: str = "larryvrh/mt5-translation-ja_zh") -> None:
		self.use_translator = use_translator
		self._translator = None
		if use_translator:
			# Default model assumes Japanese->Chinese direction; for other
			# languages or models, adjust translate() below accordingly.
			self._translator = pipeline(model=translator_model)

	@staticmethod
	def extract_audio(mp4_path: Union[str, Path], out_path: Optional[Union[str, Path]] = None) -> str:
		"""
		Extract audio from an MP4 container and save as an audio file.

		Args:
			mp4_path: Input MP4 file path.
			out_path: Optional output audio file path. If provided without an
					  extension, defaults to .mp3; if omitted, uses the input
					  filename with .mp3 extension in the same directory.

		Returns:
			Absolute path to the generated audio file (string).

		Requires:
			ffmpeg available in PATH.
		"""

		src = Path(mp4_path).expanduser().resolve()
		if not src.exists():
			raise FileNotFoundError(f"Input file not found: {src}")

		# Resolve destination path and format
		if out_path is None:
			dst = src.with_suffix(".mp3")
		else:
			dst = Path(out_path).expanduser()
			if not dst.suffix:
				dst = dst.with_suffix(".mp3")
			dst = dst.resolve()

		fmt = Path(dst).suffix.lstrip(".").lower() or "mp3"

		if Path(dst).exists():
			print("Audio file already exists, skipping extraction.")
			return str(Path(dst).resolve())

		dst.parent.mkdir(parents=True, exist_ok=True)

		if shutil.which("ffmpeg") is None:
			raise RuntimeError(
				"ffmpeg not found. Please install it first (e.g., on Linux: sudo apt-get install -y ffmpeg)."
			)

		fmt = fmt.lower()
		if fmt == "mp3":
			codec_args = ["-vn", "-codec:a", "libmp3lame", "-q:a", "2"]  # high-quality VBR
		elif fmt == "wav":
			codec_args = ["-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2"]
		elif fmt in ("m4a", "aac"):
			codec_args = ["-vn", "-c:a", "aac", "-b:a", "192k"]
		elif fmt == "flac":
			codec_args = ["-vn", "-c:a", "flac"]
		else:
			# Try stream-copy; container compatibility is not guaranteed.
			codec_args = ["-vn", "-c:a", "copy"]

		cmd = [
			"ffmpeg",
			"-hide_banner",
			"-loglevel",
			"error",
			"-y",
			"-i",
			str(src),
			*codec_args,
			str(dst),
		]

		result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
		if result.returncode != 0:
			raise RuntimeError(f"Audio extraction failed: {result.stderr.strip()}")

		return str(dst)

	def audio_to_srt(self, audio_path: str, task: str = "transcribe", language: Optional[str] = None) -> Tuple[str, Optional[str]]:
		"""
		Transcribe audio and save as SRT files. When translator is enabled,
		also save a translated SRT.

		Args:
			audio_path: Path to input audio file.
			task: Whisper task, e.g., "transcribe" or "translate".
			language: Optional language code (e.g., "ja", "zh", "en"). If None,
					  Whisper will auto-detect.

		Returns:
			(original_srt_path, translated_srt_path or None)
		"""

		base_path = str(Path(audio_path).with_suffix(""))
		original_path = base_path + "_original.srt"
		translated_path = base_path + "_translated.srt"

		# Prefer model ID instead of a machine-specific snapshot path
		model_id = "openai/whisper-large-v3-turbo"

		# Load model and processor
		model = AutoModelForSpeechSeq2Seq.from_pretrained(
			model_id, torch_dtype=torch.float16, device_map="auto"
		)
		processor = AutoProcessor.from_pretrained(model_id)

		# Whisper expects 16kHz audio
		audio, sr = librosa.load(audio_path, sr=16000)

		# Chunking
		chunk_size = sr * 30  # 30 seconds per chunk
		translated_results = []
		raw_texts = []

		# Select device and dtype
		device = "cuda" if torch.cuda.is_available() else "cpu"
		dtype = torch.float16 if device == "cuda" else torch.float32

		for i in tqdm(range(0, len(audio), chunk_size), desc="Transcribing"):
			chunk = audio[i : i + chunk_size]
			inputs = processor(chunk, sampling_rate=sr, return_tensors="pt").to(device, dtype)

			predicted_ids = model.generate(
				**inputs,
				task=task,
				language=language,
				return_timestamps=True,  # keep parameter for future support
			)
			text = processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]
			text = self.limit_consecutive_repeats(text, n=3, m=3)
			start_time = i / sr
			end_time = (i + len(chunk)) / sr

			# Always collect original text
			raw_texts.append((start_time, end_time, text))

			if self._translator is not None:
				t_text = self.translate(text)
				translated_results.append((start_time, end_time, t_text))
				print(
					f"[{self.format_srt_time(start_time)} - {self.format_srt_time(end_time)}] "
					f"{text.strip()}\n {t_text.strip()}"
				)
			else:
				print(
					f"[{self.format_srt_time(start_time)} - {self.format_srt_time(end_time)}] "
					f"{text.strip()}"
				)

		# Write SRT files
		if self._translator is not None:
			print("Saving both original and translated SRT files.")
		else:
			print("Saving only original SRT file.")

		with open(original_path, "w", encoding="utf-8") as f:
			for idx, (start, end, text) in enumerate(raw_texts, 1):
				f.write(f"{idx}\n")
				f.write(f"{self.format_srt_time(start)} --> {self.format_srt_time(end)}\n")
				f.write(text.strip() + "\n\n")

		if self._translator is not None:
			with open(translated_path, "w", encoding="utf-8") as f:
				for idx, (start, end, text) in enumerate(translated_results, 1):
					f.write(f"{idx}\n")
					f.write(f"{self.format_srt_time(start)} --> {self.format_srt_time(end)}\n")
					f.write(text.strip() + "\n\n")
		else:
			translated_path = None

		return original_path, translated_path

	@staticmethod
	def limit_consecutive_repeats(s: str, n: int, m: int) -> str:
		"""
		Thin repetition filter: If a substring repeats consecutively more than n
		times, keep at most n copies. Longer substrings are prioritized up to
		length m.

		Args:
			s: Input string.
			n: Max consecutive repeats allowed for a substring.
			m: Max substring length to consider.
		"""
		if n <= 0:
			return ""
		if m <= 0:
			return s

		result = []
		i = 0
		str_len = len(s)

		while i < str_len:
			found_repetition_for_i = False
			# Check longer substrings first
			for sub_len in range(min(m, str_len - i), 0, -1):
				substring = s[i : i + sub_len]

				count = 1
				next_pos = i + sub_len
				while s.startswith(substring, next_pos):
					count += 1
					next_pos += sub_len

				if count > 1:
					num_to_keep = min(count, n)
					result.append(substring * num_to_keep)
					i += count * sub_len
					found_repetition_for_i = True
					break

			if not found_repetition_for_i:
				result.append(s[i])
				i += 1

		return "".join(result)

	def translate(self, text: str) -> str:
		"""
		Default translation prompt for Japanese->Chinese using the selected
		sequence-to-sequence model. Adjust this logic when using other languages
		or models.
		"""
		assert self._translator is not None, "Translator is not initialized."
		return self._translator(f"<-ja2zh-> {text}")[0]["translation_text"]

	@staticmethod
	def format_srt_time(seconds: float) -> str:
		"""Format seconds to SRT timestamp 00:00:00,000"""
		hours = int(seconds // 3600)
		minutes = int((seconds % 3600) // 60)
		secs = int(seconds % 60)
		millis = int((seconds - int(seconds)) * 1000)
		return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def main(argv: Optional[list[str]] = None) -> int:
	parser = argparse.ArgumentParser(description="Transcribe MP4 to SRT, optionally translate (JA->ZH by default).")
	parser.add_argument("mp4", help="Input MP4 file path")
	parser.add_argument("-t", "--use-translator", action="store_true", help="Enable translation (default JA->ZH)")
	parser.add_argument("--translator-model", default="larryvrh/mt5-translation-ja_zh", help="Hugging Face translation model id")
	args = parser.parse_args(argv)

	# 1) Extract audio
	audio_path = CaptionTranslator.extract_audio(args.mp4)

	# 2) Transcribe (+ optional translate)
	ct = CaptionTranslator(use_translator=bool(args.use_translator), translator_model=args.translator_model)
	original_srt, translated_srt = ct.audio_to_srt(audio_path)

	# 3) Report outputs (burn-in is handled separately via merge_srt.py)
	print("SRT files generated:")
	print(f"  Original:   {original_srt}")
	if translated_srt:
		print(f"  Translated: {translated_srt}")

	return 0


if __name__ == "__main__":
	raise SystemExit(main())
