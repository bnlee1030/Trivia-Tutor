"""Turn a script into one MP3: text-to-speech per line, then stitch with ffmpeg."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from .config import Settings
from .script import Script

SAMPLE_RATE = 44100
GAP_SECONDS = 0.25  # pause between speaker turns

OPENAI_DEFAULT_VOICES = ("coral", "ash")
ELEVENLABS_DEFAULT_VOICES = ("21m00Tcm4TlvDq8ikWAM", "pNInz6obpgDQGcFmaJgB")

VOICE_STYLE = (
    "You are a podcast co-host chatting with a friend. Speak naturally and conversationally, "
    "warm and upbeat, with relaxed pacing and real enthusiasm when something is interesting."
)


def _chunks(text: str, limit: int) -> list[str]:
    """Split long turns at sentence boundaries to stay under TTS input limits."""
    if len(text) <= limit:
        return [text]
    out, cur = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if cur and len(cur) + len(sentence) + 1 > limit:
            out.append(cur)
            cur = sentence
        else:
            cur = f"{cur} {sentence}".strip()
    if cur:
        out.append(cur)
    return out


class OpenAITTS:
    limit = 4000

    def __init__(self, s: Settings):
        from openai import OpenAI

        self.client = OpenAI()
        self.model = s.openai_tts_model
        self.voices = {"A": s.voice_a or OPENAI_DEFAULT_VOICES[0], "B": s.voice_b or OPENAI_DEFAULT_VOICES[1]}

    def synth(self, speaker: str, text: str, dest: Path) -> None:
        extra = {"instructions": VOICE_STYLE} if "gpt-4o" in self.model else {}
        resp = self.client.audio.speech.create(
            model=self.model, voice=self.voices[speaker], input=text, response_format="mp3", **extra
        )
        dest.write_bytes(resp.content)


class ElevenLabsTTS:
    limit = 4500

    def __init__(self, s: Settings):
        self.key = os.environ["ELEVENLABS_API_KEY"]
        self.model = os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")
        self.voices = {"A": s.voice_a or ELEVENLABS_DEFAULT_VOICES[0], "B": s.voice_b or ELEVENLABS_DEFAULT_VOICES[1]}

    def synth(self, speaker: str, text: str, dest: Path) -> None:
        resp = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.voices[speaker]}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": self.key},
            json={"text": text, "model_id": self.model},
            timeout=180,
        )
        resp.raise_for_status()
        dest.write_bytes(resp.content)


def _tts(s: Settings):
    if s.tts_provider == "elevenlabs":
        return ElevenLabsTTS(s)
    if s.tts_provider == "openai":
        return OpenAITTS(s)
    raise ValueError(f"Unknown TTS_PROVIDER {s.tts_provider!r} (use 'openai' or 'elevenlabs')")


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def duration_seconds(path: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    return round(float(out.strip()))


def render(s: Settings, script: Script, dest: Path, workers: int = 6) -> Path:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is required (apt install ffmpeg / brew install ffmpeg).")
    tts = _tts(s)
    dest.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_s:
        tmp = Path(tmp_s)
        jobs = []  # (index, speaker, text)
        for li, line in enumerate(script.lines):
            for ci, chunk in enumerate(_chunks(line.text, tts.limit)):
                jobs.append((f"{li:05d}_{ci:02d}", line.speaker, chunk))

        def work(job):
            idx, speaker, text = job
            mp3 = tmp / f"{idx}.mp3"
            for attempt in range(3):
                try:
                    tts.synth(speaker, text, mp3)
                    break
                except Exception:
                    if attempt == 2:
                        raise
            wav = tmp / f"{idx}.wav"
            _ffmpeg("-i", str(mp3), "-ac", "1", "-ar", str(SAMPLE_RATE), str(wav))
            return idx

        print(f"  synthesizing {len(jobs)} clips with {s.tts_provider}...")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(work, jobs))

        gap = tmp / "gap.wav"
        _ffmpeg("-f", "lavfi", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono", "-t", str(GAP_SECONDS), str(gap))
        listing = tmp / "list.txt"
        with listing.open("w") as f:
            for idx, _, _ in jobs:
                f.write(f"file '{tmp / (idx + '.wav')}'\nfile '{gap}'\n")

        _ffmpeg(
            "-f", "concat", "-safe", "0", "-i", str(listing),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "96k",
            "-metadata", f"title={script.title}",
            "-metadata", f"artist={s.podcast_author}",
            "-metadata", f"album={s.podcast_title}",
            str(dest),
        )
    return dest
