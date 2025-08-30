#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Merge an MP4 video with an SRT subtitle file so the video shows subtitles.

Two modes:
1) Soft-sub (default): Mux SRT into MP4 as a selectable subtitle track (mov_text).
	- Fast, no re-encode of video/audio.
	- Command (conceptually): ffmpeg -i in.mp4 -sub_charenc UTF-8 -i subs.srt -c copy -c:s mov_text out.mp4

2) Burn-in: Render subtitles onto the video frames (re-encode video).
	- Always visible but slower and re-encodes video.
	- Command (conceptually): ffmpeg -i in.mp4 -vf "subtitles=filename=subs.srt:charenc=UTF-8" -c:a copy out.mp4

Requires: ffmpeg available in PATH.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Optional


class MergeSrtError(RuntimeError):
	pass


def _ensure_ffmpeg() -> str:
	"""Return ffmpeg path or raise if not found."""
	ffmpeg = shutil.which("ffmpeg")
	if not ffmpeg:
		raise MergeSrtError(
			"ffmpeg not found. Install via your package manager, e.g.: sudo apt-get install ffmpeg"
		)
	return ffmpeg


def _default_output_path(mp4_path: Path, burn_in: bool) -> Path:
	suffix = ".burned.mp4" if burn_in else ".with-subs.mp4"
	return mp4_path.with_name(mp4_path.stem + suffix)


def _run(cmd: list[str]) -> None:
	try:
		# Use text mode for cleaner error messages
		res = subprocess.run(cmd, check=True, text=True, capture_output=True)
		if res.stdout:
			print(res.stdout.strip())
	except subprocess.CalledProcessError as e:
		# Provide concise stderr for troubleshooting
		stderr = (e.stderr or "").strip()
		raise MergeSrtError(f"ffmpeg failed: {stderr}") from e


def merge_srt_to_mp4(
	mp4_file: str | os.PathLike,
	srt_file: str | os.PathLike,
	output_file: Optional[str | os.PathLike] = None,
	*,
	burn_in: bool = False,
	language: str = "chi",  # ISO 639-2/3, e.g., 'eng', 'chi', 'zho'
	title: Optional[str] = None,
	set_default_subs: bool = True,
	overwrite: bool = True,
) -> str:
	"""
	Combine MP4 and SRT so subtitles are visible when watching.

	Parameters:
	- mp4_file: Path to input MP4 file.
	- srt_file: Path to input SRT file (UTF-8 recommended).
	- output_file: Path to output MP4; default: '<stem>.with-subs.mp4' or '.burned.mp4'.
	- burn_in: If True, burn subtitles into video frames (re-encode). If False, add as soft-sub track.
	- language: Language code for the subtitle track (soft-sub mode).
	- title: Optional title for the subtitle track (soft-sub mode).
	- set_default_subs: Mark the added subtitle as default (soft-sub mode).
	- overwrite: Overwrite existing output file.

	Returns:
	- The path (string) to the generated MP4 file.
	"""
	ffmpeg = _ensure_ffmpeg()

	mp4_path = Path(mp4_file).expanduser().resolve()
	srt_path = Path(srt_file).expanduser().resolve()

	if not mp4_path.exists():
		raise FileNotFoundError(f"Video file not found: {mp4_path}")
	if not srt_path.exists():
		raise FileNotFoundError(f"Subtitle file not found: {srt_path}")

	out_path = (
		Path(output_file).expanduser().resolve()
		if output_file is not None
		else _default_output_path(mp4_path, burn_in)
	)
	if out_path.exists() and not overwrite:
		raise FileExistsError(f"Output file already exists: {out_path}")

	# Common flags
	yflag = ["-y"] if overwrite else []

	if burn_in:
		# Burn-in using libass via subtitles filter. Prefer filename= and charenc= for robustness.
		# Note: paths in filter args require escaping of special chars. Using filename= helps.
		filter_arg = f"subtitles=filename={shlex.quote(str(srt_path))}:charenc=UTF-8"

		cmd = [
			ffmpeg,
			*yflag,
			"-i",
			str(mp4_path),
			"-vf",
			filter_arg,
			"-c:v",
			"libx264",
			"-crf",
			"18",
			"-preset",
			"medium",
			"-c:a",
			"copy",
			str(out_path),
		]
		_run(cmd)
	else:
		# Soft-sub: mux SRT into MP4 as mov_text. Keep original streams, add subtitle.
		# -sub_charenc must appear before the SRT -i.
		cmd = [
			ffmpeg,
			*yflag,
			"-i",
			str(mp4_path),
			"-sub_charenc",
			"UTF-8",
			"-i",
			str(srt_path),
			"-map",
			"0",
			"-map",
			"1:0",
			"-c",
			"copy",
			"-c:s",
			"mov_text",
		]
		# Metadata for the subtitle stream
		if language:
			cmd += ["-metadata:s:s:0", f"language={language}"]
		if title:
			cmd += ["-metadata:s:s:0", f"title={title}"]
		if set_default_subs:
			cmd += ["-disposition:s:0", "default"]

		cmd += [str(out_path)]
		_run(cmd)

	return str(out_path)


def _parse_args(argv: Optional[list[str]] = None):
	import argparse

	p = argparse.ArgumentParser(
		description="Merge SRT with MP4: soft-sub by default, optional burn-in.",
	)
	p.add_argument("mp4", help="Input MP4 file path")
	p.add_argument("srt", help="Input SRT subtitle file path (UTF-8 recommended)")
	p.add_argument("-o", "--output", help="Output MP4 path (default: auto-generated)")
	p.add_argument(
		"--burn-in",
		action="store_true",
		help="Burn subtitles into the video (re-encode)",
	)
	p.add_argument("--lang", default="chi", help="Subtitle language code, default chi")
	p.add_argument("--title", help="Subtitle title, optional")
	p.add_argument(
		"--no-default",
		action="store_true",
		help="Do not set the added subtitle as default (soft-sub only)",
	)
	p.add_argument(
		"-n",
		"--no-overwrite",
		action="store_true",
		help="Do not overwrite existing output file",
	)
	return p.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
	args = _parse_args(argv)
	try:
		out = merge_srt_to_mp4(
			args.mp4,
			args.srt,
			output_file=args.output,
			burn_in=bool(args.burn_in),
			language=args.lang,
			title=args.title,
			set_default_subs=not args.no_default,
			overwrite=not args.no_overwrite,
		)
		print(f"Generated: {out}")
		return 0
	except Exception as e:
		print(f"Error: {e}")
		return 1


if __name__ == "__main__":
	raise SystemExit(main())

