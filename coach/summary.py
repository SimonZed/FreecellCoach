"""Bilan de fin de partie : chiffres, moments clés et conseil personnalisé."""

from __future__ import annotations

from collections import Counter
from typing import Any

from coach.texts_fr import t


def format_duration(seconds: float) -> str:
    """Formate une durée en mm:ss (ou h:mm:ss)."""
    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def build_summary(
    *,
    won: bool,
    moves: int,
    solution_length: int,
    elapsed: float,
    hints: int,
    full_hints: int,
    errors: list[dict[str, Any]],
    entries: list[dict[str, Any]],
    level: int,
    proven_lost: bool = False,
) -> dict[str, Any]:
    """Construit un bilan JSON prêt à afficher."""
    result_label = t("ui.win") if won else (t("mistake.POINT_OF_NO_RETURN.title") if proven_lost else t("ui.lose"))
    counter = Counter(error.get("type", "INCONNU") for error in errors)
    advice = _advice(counter)

    best = _best_moment(entries)
    worst = _worst_moment(entries)
    turning = _turning_point(entries, errors, proven_lost)

    return {
        "won": won,
        "result": "won" if won else ("lost" if proven_lost else "abandoned"),
        "result_label": result_label,
        "stats": {
            "moves": moves,
            "solution_length": solution_length,
            "time": format_duration(elapsed),
            "time_seconds": round(elapsed, 1),
            "hints": hints,
            "full_hints": full_hints,
            "errors": len(errors),
            "level": level,
        },
        "moments": {
            "best": best,
            "worst": worst,
            "turning": turning,
        },
        "errors_by_type": dict(counter),
        "advice": advice,
    }


def _best_moment(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    preferred = ("FONDATION", "LIBERE_CARTE_BASSE", "VIDE_COLONNE", "PLACE_ROI")
    for label in preferred:
        for entry in entries:
            if entry.get("is_error"):
                continue
            if label in (entry.get("labels") or []):
                return {
                    "n": entry.get("n"),
                    "text": entry.get("text") or entry.get("description"),
                    "label": label,
                }
    return None


def _worst_moment(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    danger = [entry for entry in entries if entry.get("severity") == "danger"]
    warnings = [entry for entry in entries if entry.get("is_error")]
    candidates = danger or warnings
    if not candidates:
        return None
    entry = candidates[0]
    return {
        "n": entry.get("n"),
        "text": entry.get("error_text") or entry.get("text") or entry.get("description"),
        "type": entry.get("error_type"),
    }


def _turning_point(
    entries: list[dict[str, Any]],
    errors: list[dict[str, Any]],
    proven_lost: bool,
) -> dict[str, Any] | None:
    if not proven_lost and not errors:
        return None
    # Le point de bascule est le coup qui précède la première alerte grave.
    for index, entry in enumerate(entries):
        if entry.get("severity") == "danger":
            previous = entries[index - 1] if index > 0 else entry
            return {"n": previous.get("n"), "text": previous.get("text") or previous.get("description")}
    if errors:
        first = errors[0]
        return {"n": first.get("move_n"), "text": first.get("text")}
    return None


def _advice(counter: Counter[str]) -> str:
    if counter.get("POINT_OF_NO_RETURN"):
        return "Avant un coup risqué, demandez un indice ou testez la position avec le coach."
    if counter.get("WASTED_FREECELL") or counter.get("CELL_COST"):
        return "Économisez les cellules libres : cherchez d'abord une destination sur une colonne."
    if counter.get("WASTED_REVERSE"):
        return "Évitez les allers-retours : chaque coup doit faire avancer le plan."
    if counter.get("UNSAFE_FOUNDATION"):
        return "Laissez l'auto-play gérer les montées sûres et vérifiez les montées manuelles."
    return "Continuez à lire la donne avant de jouer : planifier est la première compétence du FreeCell."


__all__ = ["build_summary", "format_duration"]
