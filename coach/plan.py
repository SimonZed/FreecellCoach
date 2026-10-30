"""Construction du plan global affiché avant le premier coup.

Le plan est volontairement court (3 à 6 points) et priorisé : cartes basses
enterrées, colonnes faciles à vider, rois mal placés, économie des cellules.
Il ne dépend pas du solveur : il décrit ce qu'un professeur dirait en
regardant la donne.
"""

from __future__ import annotations

from typing import Any

from coach.analyzer import AnalysisReport, CardSpot, analyze
from coach.texts_fr import t
from engine.state import State


def build_plan(state: State, report: AnalysisReport | None = None) -> dict[str, Any]:
    """Renvoie un plan de jeu structuré et prêt à afficher."""
    report = report or analyze(state)
    points: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(kind: str, text: str, **extra: Any) -> None:
        if text in seen or len(points) >= 6:
            return
        seen.add(text)
        points.append({"kind": kind, "text": text, **extra})

    # 1. Cartes basses enterrées : la priorité absolue.
    buried = [spot for spot in report.buried_low if spot.location == "column"]
    buried.sort(key=lambda spot: (-spot.depth, spot.card.rank))
    for spot in buried[:2]:
        if spot.column is None:
            continue
        where = _where(spot)
        if spot.depth >= 2:
            add(
                "low_card",
                t(
                    "plan.priority_low",
                    card=spot.card.symbol,
                    where=where,
                    above=spot.depth,
                ),
                card=spot.card.code,
                column=spot.column,
            )
        elif spot.depth == 1:
            add(
                "low_card",
                t("plan.priority_low_one", card=spot.card.symbol, where=where),
                card=spot.card.code,
                column=spot.column,
            )
        else:
            add(
                "low_card",
                t("plan.priority_low_short", card=spot.card.symbol, where=where),
                card=spot.card.code,
                column=spot.column,
            )

    # 2. Cartes basses coincées sous une carte haute.
    for spot in report.buried_low:
        if spot.location != "column" or spot.column is None:
            continue
        column = state.columns[spot.column]
        if spot.index + 1 < len(column):
            blocker = column[spot.index + 1]
            if blocker.rank >= 10:
                add(
                    "blocked",
                    t(
                        "plan.blocked_low",
                        card=spot.card.symbol,
                        blocker=blocker.symbol,
                        column=spot.column + 1,
                    ),
                    card=spot.card.code,
                    blocker=blocker.code,
                    column=spot.column,
                )

    # 3. Colonne facile à vider.
    for candidate in report.easiest_columns:
        if 2 <= candidate.length <= 5 and candidate.emptyable_estimate <= 4:
            key = "plan.column_empty_one" if candidate.emptyable_estimate == 1 else "plan.column_empty"
            add(
                "empty_column",
                t(
                    key,
                    column=candidate.index + 1,
                    moves=candidate.emptyable_estimate,
                ),
                column=candidate.index,
            )
            break

    # 4. Rois mal placés.
    if report.misplaced_kings:
        king = report.misplaced_kings[0]
        if king.location == "column" and king.column is not None:
            add(
                "king",
                t("plan.king", card=king.card.symbol, column=king.column + 1),
                card=king.card.code,
                column=king.column,
            )
        else:
            add(
                "king",
                t("plan.king_cell", card=king.card.symbol),
                card=king.card.code,
            )

    # 5. As accessibles ou non (on ignore ceux déjà montés en fondation).
    aces_in_play = [spot for spot in report.aces if spot.location != "foundation"]
    twos_in_play = [spot for spot in report.twos if spot.location != "foundation"]
    accessible_aces = [
        spot for spot in aces_in_play if spot.location in ("column", "freecell") and spot.depth == 0
    ]
    specific_ace = any(
        point.get("kind") == "low_card" and str(point.get("card", "")).startswith("A")
        for point in points
    )
    if aces_in_play and not accessible_aces and not report.empty_columns and not specific_ace:
        add("foundation", t("plan.no_ace"))

    # 6. Économie des cellules libres.
    if report.freecells_used > 0 or not report.empty_columns:
        add("freecell", t("plan.freecell_economy"))

    # 7. Capacité de supermove (utile au débutant, mais pas prioritaire).
    if len(points) < 5 and report.supermove >= 3:
        key = "plan.supermove_one" if report.supermove == 1 else "plan.supermove"
        add("supermove", t(key, capacity=report.supermove))

    if not points:
        add("foundation", t("plan.foundation"))

    # Un dernier point de méthode, jamais redondant.
    if len(points) < 4:
        add("foundation", t("plan.foundation"))

    summary = t(
        "plan.summary",
        aces=len(aces_in_play),
        twos=len(twos_in_play),
        empty_columns=len(report.empty_columns),
        empty_cells=report.freecells_available,
    )
    return {
        "points": points[:6],
        "summary": summary,
        "analysis": report.to_dict(),
    }


def _where(spot: CardSpot) -> str:
    if spot.location == "column" and spot.column is not None:
        return f"colonne {spot.column + 1}"
    if spot.location == "freecell":
        return f"cellule libre {spot.index + 1}"
    return "fondation"


def plan_text(plan: dict[str, Any]) -> str:
    """Version texte du plan, pour les journaux et les tests."""
    lines = [point["text"] for point in plan.get("points", [])]
    return "\n".join(lines)


def focus_column(state: State, report: AnalysisReport | None = None) -> int:
    """Colonne la plus prioritaire, utilisée pour les indices légers."""
    report = report or analyze(state)
    if report.most_urgent:
        spot = report.most_urgent[0]
        if spot.column is not None:
            return spot.column
    if report.easiest_columns:
        return report.easiest_columns[0].index
    for column in report.columns:
        if not column.empty:
            return column.index
    return 0


def low_cards_lesson(state: State, report: AnalysisReport | None = None) -> str:
    """Petite phrase pédagogique sur les cartes basses."""
    report = report or analyze(state)
    if not report.buried_low:
        return t("plan.foundation")
    spot = report.most_urgent[0]
    return t(
        "plan.priority_low",
        card=spot.card.symbol,
        where=_where(spot),
        above=spot.depth,
    )


__all__ = ["build_plan", "focus_column", "low_cards_lesson", "plan_text"]
