"""Settings, read from environment variables so the same code runs locally and in GitHub Actions."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


@dataclass
class Settings:
    # --- Podcast identity (shows up in Apple Podcasts) ---
    podcast_title: str = field(default_factory=lambda: _env("PODCAST_TITLE", "Trivia Tutor"))
    podcast_author: str = field(default_factory=lambda: _env("PODCAST_AUTHOR", "Trivia Tutor"))
    podcast_description: str = field(
        default_factory=lambda: _env(
            "PODCAST_DESCRIPTION",
            "Two friends talk through last night's Jeopardy! categories, and any topic you throw at them, "
            "so you know every answer without watching a minute of TV.",
        )
    )
    # Public base URL where docs/ is served (GitHub Pages), e.g. https://you.github.io/Trivia-Tutor
    site_url: str = field(default_factory=lambda: _env("SITE_URL").rstrip("/"))

    # --- Hosts ---
    host_a: str = field(default_factory=lambda: _env("HOST_A_NAME", "Maya"))
    host_b: str = field(default_factory=lambda: _env("HOST_B_NAME", "Theo"))

    # --- Script generation (Claude) ---
    claude_model: str = field(default_factory=lambda: _env("CLAUDE_MODEL", "claude-opus-5-5"))
    claude_effort: str = field(default_factory=lambda: _env("CLAUDE_EFFORT", "high"))

    # --- Text to speech ---
    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "openai"))  # openai | elevenlabs
    openai_tts_model: str = field(default_factory=lambda: _env("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"))
    voice_a: str = field(default_factory=lambda: _env("VOICE_A", ""))
    voice_b: str = field(default_factory=lambda: _env("VOICE_B", ""))

    # --- Daily drill (single narrator, free voice by default) ---
    drill_tts: str = field(default_factory=lambda: _env("DRILL_TTS", "piper"))  # piper | kokoro | edge | openai
    drill_voice: str = field(default_factory=lambda: _env("DRILL_VOICE", ""))
    drill_hooks_model: str = field(default_factory=lambda: _env("DRILL_HOOKS_MODEL", "claude-haiku-5-5"))
    drill_hooks: bool = field(default_factory=lambda: _env("DRILL_HOOKS", "1") != "0")

    # --- Paths ---
    docs_dir: Path = ROOT / "docs"
    output_dir: Path = field(default_factory=lambda: Path(_env("OUTPUT_DIR", str(ROOT / "output"))))

    @property
    def episodes_json(self) -> Path:
        return self.docs_dir / "episodes.json"

    @property
    def feed_path(self) -> Path:
        return self.docs_dir / "feed.xml"
