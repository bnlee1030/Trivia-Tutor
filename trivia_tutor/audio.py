"""Turn a script into an episode: voices, music stings, answer pauses, captions and chapters.

Each spoken turn is synthesized separately (OpenAI or ElevenLabs), converted to the same WAV
format, and laid out on a timeline with:
  - an intro sting after the cold open, a short sting between segments, an outro sting at the end
    (original synthesized motifs; drop intro/transition/outro/tick .mp3 files into assets/music/ to use your own)
  - silence with a soft clock tick after every [PAUSE] line, so the listener can answer
Because every clip's length is known exactly, the same timeline gives WebVTT captions and
Podcasting 2.0 JSON chapters for free.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import requests

from . import show as showmod
from .config import ROOT, Settings
from .script import SEGMENT_TITLES, Script

SAMPLE_RATE = 44100
GAP_SECONDS = 0.25  # between speaker turns
MUSIC_DIR = ROOT / "assets" / "music"

ELEVENLABS_DEFAULT_VOICES = ("21m00Tcm4TlvDq8ikWAM", "pNInz6obpgDQGcFmaJgB")
VOICE_STYLE = (
    "You are a podcast co-host chatting with a friend. Speak naturally and conversationally, "
    "warm and upbeat, with relaxed pacing and real enthusiasm when something is interesting."
)


@dataclass
class Rendered:
    mp3: Path
    duration_s: float
    speech_s: float
    vtt: str
    chapters: dict
    timeline: list[dict] = field(default_factory=list)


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


# ------------------------------------------------------------------ voices


class OpenAITTS:
    limit = 4000

    def __init__(self, s: Settings, voices: dict[str, str]):
        from openai import OpenAI

        self.client = OpenAI()
        self.model = s.openai_tts_model
        self.voices = voices

    def synth(self, speaker: str, text: str, dest: Path) -> None:
        extra = {"instructions": VOICE_STYLE} if "gpt-4o" in self.model else {}
        resp = self.client.audio.speech.create(
            model=self.model, voice=self.voices[speaker], input=text, response_format="mp3", **extra
        )
        dest.write_bytes(resp.content)


class ElevenLabsTTS:
    limit = 4500

    def __init__(self, s: Settings, voices: dict[str, str]):
        self.key = os.environ["ELEVENLABS_API_KEY"]
        self.model = os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")
        self.voices = voices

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


# ---- free voices (run on the machine itself; no API key, no per-use cost)

CACHE_DIR = Path(os.environ.get("TRIVIA_TUTOR_CACHE", Path.home() / ".cache" / "trivia-tutor"))


class PiperTTS:
    """Piper: open-source, fast on a plain CPU, decent quality. Voice models download once (~60 MB)."""
    limit = 2000
    default_voice = "en_US-lessac-medium"

    def __init__(self, voice: str = ""):
        from piper_tts import PiperVoice
        from piper_tts.download_voices import download_voice

        name = voice or self.default_voice
        model_dir = CACHE_DIR / "piper"
        model_dir.mkdir(parents=True, exist_ok=True)
        if not (model_dir / f"{name}.onnx").exists():
            name = download_voice(name, model_dir)
        self.voice = PiperVoice.load(model_dir / f"{name}.onnx")
        self.lock = threading.Lock()  # the phonemizer isn't thread-safe

    def synth(self, speaker: str, text: str, dest: Path) -> None:
        with self.lock, wave.open(str(dest), "wb") as w:
            self.voice.synthesize_wav(text, w)


class KokoroTTS:
    """Kokoro: open-weights 82M-parameter model, very natural; heavier install (PyTorch) and slower on CPU."""
    limit = 1500
    default_voice = "af_heart"

    def __init__(self, voice: str = ""):
        from kokoro import KPipeline

        self.pipeline = KPipeline(lang_code="a")
        self.voice = voice or self.default_voice
        self.lock = threading.Lock()

    def synth(self, speaker: str, text: str, dest: Path) -> None:
        import numpy as np

        with self.lock:
            parts = [audio for _, _, audio in self.pipeline(text, voice=self.voice)]
        pcm = (np.clip(np.concatenate([np.asarray(p) for p in parts]), -1, 1) * 32767).astype("<i2")
        with wave.open(str(dest), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(pcm.tobytes())


class EdgeTTS:
    """Microsoft Edge's online neural voices via the edge-tts package. Free and excellent, but unofficial:
    it uses an endpoint Microsoft doesn't publish for this, so it could stop working."""
    limit = 3000
    default_voice = "en-US-AvaMultilingualNeural"

    def __init__(self, voice: str = ""):
        self.voice = voice or self.default_voice

    def synth(self, speaker: str, text: str, dest: Path) -> None:
        import asyncio

        import edge_tts

        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")  # honor a proxy if there is one
        asyncio.run(edge_tts.Communicate(text, self.voice, proxy=proxy).save(str(dest)))


FREE_VOICES = {"piper": PiperTTS, "kokoro": KokoroTTS, "edge": EdgeTTS}


def free_tts(provider: str, voice: str = ""):
    if provider not in FREE_VOICES:
        raise ValueError(f"Unknown free voice {provider!r} (use one of {', '.join(FREE_VOICES)})")
    return FREE_VOICES[provider](voice)


def _tts(s: Settings, show: dict):
    if s.tts_provider in FREE_VOICES:
        return free_tts(s.tts_provider, s.voice_a)
    if s.tts_provider == "elevenlabs":
        voices = {"A": s.voice_a or ELEVENLABS_DEFAULT_VOICES[0], "B": s.voice_b or ELEVENLABS_DEFAULT_VOICES[1]}
        return ElevenLabsTTS(s, voices)
    if s.tts_provider == "openai":
        voices = {"A": s.voice_a or show["hosts"]["A"]["voice"], "B": s.voice_b or show["hosts"]["B"]["voice"]}
        return OpenAITTS(s, voices)
    raise ValueError(f"Unknown TTS_PROVIDER {s.tts_provider!r} (use 'openai' or 'elevenlabs')")


# ------------------------------------------------------------------ ffmpeg helpers


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _to_wav(src: Path, dest: Path) -> Path:
    _ffmpeg("-i", str(src), "-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", str(dest))
    return dest


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def duration_seconds(path: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    return round(float(out.strip()))


# ------------------------------------------------------------------ music (original synthesized stings)

# Notes as (start seconds, frequency Hz). Bell-like tones: a few harmonics with an exponential decay.
C5, E5, G5, A5, C6, E6 = 523.25, 659.25, 783.99, 880.0, 1046.5, 1318.5
MOTIFS = {
    "intro": ([(0.0, C5), (0.14, E5), (0.28, G5), (0.42, C6), (0.62, C6), (0.62, E5), (0.62, G5)], 2.6),
    "transition": ([(0.0, G5), (0.12, C6)], 1.1),
    "outro": ([(0.0, C6), (0.16, G5), (0.32, E5), (0.48, A5), (0.7, C5), (0.7, E5), (0.7, G5)], 3.0),
}


def _tone_expr(notes: list[tuple[float, float]], gain: float) -> str:
    parts = []
    for t0, f in notes:
        d = f"(t-{t0})"
        parts.append(f"gte(t,{t0})*(sin(2*PI*{f}*{d})+0.35*sin(4*PI*{f}*{d})+0.12*sin(6*PI*{f}*{d}))*exp(-3.2*{d})")
    return f"{gain}*({'+'.join(parts)})".replace(",", "\\,")  # commas must be escaped inside a filter option


def music_clip(name: str, workdir: Path) -> Path:
    """WAV for a sting: your assets/music/<name>.mp3|.wav if present, otherwise the built-in motif."""
    for ext in ("mp3", "wav", "m4a"):
        custom = MUSIC_DIR / f"{name}.{ext}"
        if custom.exists():
            return _to_wav(custom, workdir / f"music-{name}.wav")
    dest = workdir / f"music-{name}.wav"
    if name == "tick":
        expr = "0.18*sin(2*PI*1900*t)*exp(-70*t)"
        _ffmpeg("-f", "lavfi", "-i", f"aevalsrc={expr}:s={SAMPLE_RATE}:d=0.06", "-ac", "1", "-sample_fmt", "s16", str(dest))
        return dest
    notes, length = MOTIFS[name]
    expr = _tone_expr(notes, 0.16)
    _ffmpeg("-f", "lavfi", "-i", f"aevalsrc={expr}:s={SAMPLE_RATE}:d={length}",
            "-af", f"afade=t=out:st={length - 0.6}:d=0.6,aecho=0.8:0.6:60:0.25", "-ac", "1", "-sample_fmt", "s16", str(dest))
    return dest


def silence(seconds: float, workdir: Path, name: str) -> Path:
    dest = workdir / f"{name}.wav"
    if not dest.exists():
        _ffmpeg("-f", "lavfi", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono", "-t", f"{seconds:.3f}", "-sample_fmt", "s16", str(dest))
    return dest


def pause_clip(seconds: int, workdir: Path) -> Path:
    """Silence with a soft tick each second: the listener's cue to answer."""
    dest = workdir / f"pause-{seconds}.wav"
    if dest.exists():
        return dest
    tick = music_clip("tick", workdir)
    gap = silence(1.0 - wav_seconds(tick), workdir, "tick-gap")
    listing = workdir / f"pause-{seconds}.txt"
    listing.write_text("".join(f"file '{tick}'\nfile '{gap}'\n" for _ in range(seconds)))
    _ffmpeg("-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(dest))
    return dest


# ------------------------------------------------------------------ captions and chapters


def _ts(seconds: float) -> str:
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


def build_vtt(timeline: list[dict], names: dict[str, str]) -> str:
    cues = ["WEBVTT", ""]
    for i, item in enumerate(t for t in timeline if t["kind"] == "speech"):
        cues += [str(i + 1), f"{_ts(item['start'])} --> {_ts(item['end'])}", f"<v {names[item['speaker']]}>{item['text']}", ""]
    return "\n".join(cues)


def build_chapters(timeline: list[dict], title: str) -> dict:
    chapters, seen = [], set()
    for item in timeline:
        seg = item.get("segment")
        if item["kind"] in ("speech", "music") and seg and seg not in seen:
            seen.add(seg)
            chapters.append({"startTime": round(item["start"], 2), "title": SEGMENT_TITLES.get(seg, seg.replace("_", " ").title())})
    if chapters:
        chapters[0]["startTime"] = 0
    return {"version": "1.2.0", "title": title, "chapters": chapters}


# ------------------------------------------------------------------ render


def render(s: Settings, show: dict, script: Script, dest: Path, names: dict[str, str], workers: int = 6, tts=None) -> Rendered:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is required (apt install ffmpeg / brew install ffmpeg).")
    tts = tts or _tts(s, show)
    music_on = bool(showmod.knob(show, "music"))
    pause_s = int(showmod.knob(show, "pause_seconds"))
    dest.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_s:
        tmp = Path(tmp_s)
        jobs = []  # (key, speaker, text)
        for li, line in enumerate(script.lines):
            for ci, chunk in enumerate(_chunks(line.text, tts.limit)):
                jobs.append((f"{li:05d}_{ci:02d}", line.speaker, chunk))

        def work(job):
            key, speaker, text = job
            mp3 = tmp / f"{key}.mp3"
            for attempt in range(3):
                try:
                    tts.synth(speaker, text, mp3)
                    break
                except Exception:
                    if attempt == 2:
                        raise
            return _to_wav(mp3, tmp / f"{key}.wav")

        print(f"  synthesizing {len(jobs)} clips with {s.tts_provider}...")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            wavs = dict(zip((j[0] for j in jobs), pool.map(work, jobs)))

        gap = silence(GAP_SECONDS, tmp, "gap")
        seg_gap = silence(0.6, tmp, "segment-gap")
        timeline: list[dict] = []
        clock = 0.0

        def add(path: Path, kind: str, **info):
            nonlocal clock
            secs = wav_seconds(path)
            timeline.append({"kind": kind, "path": path, "start": clock, "end": clock + secs, **info})
            clock += secs

        segments = script.segments()
        if music_on and (not segments or segments[0] != "cold_open"):
            add(music_clip("intro", tmp), "music", segment=segments[0] if segments else "")
        prev_seg = None
        for li, line in enumerate(script.lines):
            if prev_seg is not None and line.segment != prev_seg:
                if music_on:
                    sting = "intro" if prev_seg == "cold_open" else "transition"
                    add(music_clip(sting, tmp), "music", segment=line.segment)
                else:
                    add(seg_gap, "gap")
            prev_seg = line.segment
            for ci, chunk in enumerate(_chunks(line.text, tts.limit)):
                add(wavs[f"{li:05d}_{ci:02d}"], "speech", speaker=line.speaker, text=chunk, segment=line.segment)
            add(gap, "gap")
            if line.pause:
                add(pause_clip(pause_s, tmp), "pause")
        if music_on:
            add(music_clip("outro", tmp), "music")

        listing = tmp / "list.txt"
        listing.write_text("".join(f"file '{t['path']}'\n" for t in timeline))
        _ffmpeg(
            "-f", "concat", "-safe", "0", "-i", str(listing),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "96k",
            "-metadata", f"title={script.title}",
            "-metadata", f"artist={s.podcast_author}",
            "-metadata", f"album={s.podcast_title}",
            str(dest),
        )
        speech = sum(t["end"] - t["start"] for t in timeline if t["kind"] == "speech")
        for t in timeline:
            t.pop("path")
    return Rendered(mp3=dest, duration_s=clock, speech_s=speech, vtt=build_vtt(timeline, names),
                    chapters=build_chapters(timeline, script.title), timeline=timeline)
