"""Optional AI narration through OpenRouter.

Important: the AI only receives a factual report already computed by the
coach. It rephrases; it does not decide moves and does not invent cards.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

import config

logger = logging.getLogger("freecell_coach.narration")


def is_enabled() -> bool:
    """True if OpenRouter is configured."""
    return bool(config.OPENROUTER_ENABLED and config.OPENROUTER_API_KEY)


def narrate(
    analysis: dict,
    plan: dict,
    *,
    context: str = "start of game",
    timeout: float = 15.0,
) -> dict:
    """Rephrase the factual plan into a short natural text.

    Returns:
        ``{"available": bool, "text": str, "model": str}``
    """
    if not is_enabled():
        return {
            "available": False,
            "text": "AI narration is disabled. Set OPENROUTER_API_KEY in .env.",
            "model": None,
        }
    factual = {
        "context": context,
        "analysis": analysis,
        "plan": plan,
    }
    prompt = (
        "You are an English-speaking FreeCell coach, pedagogical and concise. "
        "Using the JSON report below, write 3 to 5 sentences that explain "
        "the game plan to a beginner. Mention only cards, columns and numbers "
        "present in the JSON. Do not suggest any move that is not in the plan. "
        "Never invent a card or a rule.\n\n"
        + json.dumps(factual, ensure_ascii=False)
    )
    payload = {
        "model": config.OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": "You rephrase a factual report without inventing anything."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 320,
    }
    request = urllib.request.Request(
        config.OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
            "HTTP-Referer": "http://127.0.0.1",
            "X-Title": "FreeCell Coach",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
        return {"available": True, "text": text, "model": config.OPENROUTER_MODEL}
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError) as exc:
        logger.warning("OpenRouter narration unavailable: %s", exc)
        return {
            "available": False,
            "text": "AI narration could not be generated. The factual plan is still available.",
            "model": config.OPENROUTER_MODEL,
        }


__all__ = ["is_enabled", "narrate"]
