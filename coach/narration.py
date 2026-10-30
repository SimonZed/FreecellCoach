"""Narration IA optionnelle via OpenRouter.

Important : l'IA ne reçoit qu'un rapport factuel déjà calculé par le coach.
Elle reformule, elle ne décide pas des coups et n'invente pas de cartes.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

import config

logger = logging.getLogger("freecell_coach.narration")


def is_enabled() -> bool:
    """Vrai si OpenRouter est configuré."""
    return bool(config.OPENROUTER_ENABLED and config.OPENROUTER_API_KEY)


def narrate(
    analysis: dict,
    plan: dict,
    *,
    context: str = "début de partie",
    timeout: float = 15.0,
) -> dict:
    """Reformule le plan factuel en un court texte naturel.

    Returns:
        ``{"available": bool, "text": str, "model": str}``
    """
    if not is_enabled():
        return {
            "available": False,
            "text": "La narration IA est désactivée. Renseignez OPENROUTER_API_KEY dans .env.",
            "model": None,
        }
    factual = {
        "contexte": context,
        "analyse": analysis,
        "plan": plan,
    }
    prompt = (
        "Tu es un coach de FreeCell francophone, pedagogue et concis. "
        "À partir du rapport JSON ci-dessous, rédige 3 à 5 phrases qui expliquent "
        "le plan de jeu à un débutant. Ne cite que des cartes, colonnes et chiffres "
        "présents dans le JSON. Ne propose aucun coup qui ne figure pas dans le plan. "
        "N'invente jamais une carte ni une règle.\n\n"
        + json.dumps(factual, ensure_ascii=False)
    )
    payload = {
        "model": config.OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": "Tu reformules un rapport factuel, sans inventer."},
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
        logger.warning("Narration OpenRouter indisponible : %s", exc)
        return {
            "available": False,
            "text": "La narration IA n'a pas pu être générée. Le plan factuel reste disponible.",
            "model": config.OPENROUTER_MODEL,
        }


__all__ = ["is_enabled", "narrate"]
