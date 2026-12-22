"""Running cost estimate for an episode: Claude tokens, web searches and text-to-speech minutes.

Prices are list prices per million tokens at the time of writing; they're estimates for your own
budgeting, not a bill. Update PRICES if they change.
"""

from __future__ import annotations

from dataclasses import dataclass, field

PRICES = {  # model: (input $/MTok, output $/MTok)
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
WEB_SEARCH_PER_1K = 10.0
TTS_PER_MINUTE = {"openai": 0.015, "elevenlabs": 0.30, "piper": 0.0, "kokoro": 0.0, "edge": 0.0}


def _get(obj, name, default=0):
    v = getattr(obj, name, None) if not isinstance(obj, dict) else obj.get(name)
    return v if v is not None else default


@dataclass
class Ledger:
    items: list[dict] = field(default_factory=list)

    def add_claude(self, label: str, model: str, usage) -> None:
        pin, pout = PRICES.get(model, PRICES["claude-opus-5-5"])
        inp = _get(usage, "input_tokens") + 1.25 * _get(usage, "cache_creation_input_tokens") + 0.1 * _get(usage, "cache_read_input_tokens")
        out = _get(usage, "output_tokens")
        searches = _get(_get(usage, "server_tool_use", {}) or {}, "web_search_requests")
        usd = inp * pin / 1e6 + out * pout / 1e6 + searches * WEB_SEARCH_PER_1K / 1000
        self.items.append({"label": label, "model": model, "input_tokens": int(inp), "output_tokens": int(out),
                           "searches": int(searches), "usd": round(usd, 4)})

    def add_tts(self, provider: str, seconds: float) -> None:
        usd = seconds / 60 * TTS_PER_MINUTE.get(provider, 0.015)
        self.items.append({"label": f"voices ({provider})", "seconds": round(seconds), "usd": round(usd, 4)})

    @property
    def total(self) -> float:
        return round(sum(i["usd"] for i in self.items), 3)

    def summary(self) -> dict:
        by_label: dict[str, float] = {}
        for i in self.items:
            by_label[i["label"]] = round(by_label.get(i["label"], 0) + i["usd"], 4)
        return {"total_usd": self.total, "parts": by_label}
