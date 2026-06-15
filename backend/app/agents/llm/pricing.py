"""Approximate model pricing (USD per 1K tokens) for cost tracking.

Used to estimate per-call cost when a provider does not return billed cost.
Values are intentionally conservative and easy to update; unknown models cost
0 (the default demo model, Gemini Flash, is free-tier). Keep this in sync with
provider pricing pages.
"""

from __future__ import annotations

# (input_per_1k, output_per_1k)
PRICING: dict[str, tuple[float, float]] = {
    # Google Gemini (free tier available; listed paid rates as upper bound)
    "gemini-2.0-flash": (0.0, 0.0),
    "gemini-1.5-flash": (0.0, 0.0),
    "gemini-1.5-pro": (0.00125, 0.005),
    # OpenAI
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4o": (0.0025, 0.01),
    # Anthropic
    "claude-3-5-haiku-latest": (0.0008, 0.004),
    "claude-3-5-sonnet-latest": (0.003, 0.015),
}


def estimate_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    in_rate, out_rate = PRICING.get(model, (0.0, 0.0))
    return (tokens_in / 1000.0) * in_rate + (tokens_out / 1000.0) * out_rate
