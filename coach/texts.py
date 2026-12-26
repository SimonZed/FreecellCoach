"""All user-facing texts displayed by the application.

This module is the single place where UI strings live: the interface, the
coach and error messages all read their strings from here. Keys are semantic
and stable; only the ``TEXTS`` dictionary needs to be duplicated for another
language.
"""

from __future__ import annotations

TEXTS: dict[str, str] = {
    # --- General interface -------------------------------------------
    "app.name": "FreeCell Coach",
    "app.tagline": "Learn, play, improve.",
    "ui.new_deal": "New deal",
    "ui.deal_number": "Microsoft no.",
    "ui.random_seed": "Random seed",
    "ui.level": "Level",
    "ui.play": "Play",
    "ui.cancel": "Cancel",
    "ui.close": "Close",
    "ui.undo": "Undo",
    "ui.redo": "Redo",
    "ui.hint": "Hint",
    "ui.restart": "Restart",
    "ui.solution": "Solution",
    "ui.stats": "Statistics",
    "ui.lessons": "Lessons",
    "ui.tutorial": "Tutorial",
    "ui.settings": "Settings",
    "ui.plan": "Game plan",
    "ui.analysis": "Analysis",
    "ui.coach": "Coach",
    "ui.freecells": "Free cells",
    "ui.foundations": "Foundations",
    "ui.columns": "Columns",
    "ui.deal": "Deal",
    "ui.moves": "Moves",
    "ui.time": "Time",
    "ui.hints_used": "Hints",
    "ui.errors": "Errors",
    "ui.level_short": "Lv.",
    "ui.new_game": "New game",
    "ui.demonstration": "Walkthrough",
    "ui.next": "Next",
    "ui.previous": "Previous",
    "ui.stop": "Stop",
    "ui.play_solution": "Replay the solution",
    "ui.import_export": "Import / export",
    "ui.copy": "Copy",
    "ui.import": "Import",
    "ui.export": "Export",
    "ui.no_net": "No-net mode",
    "ui.animations": "Animations",
    "ui.speed": "Speed",
    "ui.theme": "Theme",
    "ui.language": "Language",
    "ui.back": "Back",
    "ui.continue": "Continue",
    "ui.choose": "Choose",
    "ui.loading": "Loading…",
    "ui.error": "Error",
    "ui.win": "Game won!",
    "ui.lose": "Game lost",
    "ui.deal_won": "Congratulations, this deal is solved.",
    "ui.auto_play_on": "Safe auto-play",
    "ui.hint_light": "Light hint",
    "ui.hint_medium": "Medium hint",
    "ui.hint_full": "Full hint",
    "ui.ask_hint": "Ask for a hint",
    "ui.why": "Why?",
    "ui.last_safe": "Back to the last safe move",
    "ui.new_deal_level": "Level {level} deal",
    "ui.ms_deal": "Microsoft deal #{number}",
    "ui.random_deal": "Random deal (seed {seed})",
    "ui.solution_step": "Move {current} of {total}",
    "ui.analysis_pending": "Analyzing…",
    "ui.position_safe": "Position still winnable.",
    "ui.position_unknown": "Inconclusive analysis (time limit exceeded).",
    "ui.position_lost": "Unsolvable position: no way back.",
    "ui.saved": "Saved.",
    "ui.deal_rejected": "Unsolvable or unresolved within the time limit: the deal was replaced.",
    "level.1": "Beginner",
    "level.2": "Intermediate",
    "level.3": "Skilled",
    "level.4": "Advanced",
    "level.5": "Expert",
    "level.desc.1": "Low cards accessible, relaxed pace.",
    "level.desc.2": "A few maneuvers needed to unblock the deal.",
    "level.desc.3": "Planning and careful use of free cells.",
    "level.desc.4": "Deep low cards, limited resources.",
    "level.desc.5": "Scarce resources and heavy search effort.",

    # --- Coaching labels ---------------------------------------------
    "label.LIBERE_CARTE_BASSE": "Free a low card",
    "label.VIDE_COLONNE": "Empty a column",
    "label.CONSTRUIT_SEQUENCE": "Build a sequence",
    "label.LIBERE_CELLULE": "Free a cell",
    "label.PLACE_ROI": "Place a king",
    "label.FONDATION": "Move to foundation",
    "label.PREPARATION": "Preparation",
    "label.SUPERMOVE": "Supermove",
    "label.AUTOPLAY": "Auto-play",
    "label.EVITE_CELLULE": "Save a cell",
    "label.FONDATION_RISQUE": "Manual foundation move",

    # --- Move explanations -------------------------------------------
    "explain.FONDATION": "{card} moves to the foundation safely.",
    "explain.FONDATION_RISQUE": "{card} moves to the foundation: manual move, make sure it was not needed in play.",
    "explain.LIBERE_CARTE_BASSE": "Frees the {low_card}, which was buried{above_phrase}.",
    "explain.LIBERE_CARTE_BASSE_GENERIC": "Frees a low card that was buried.",
    "explain.LIBERE_CARTE_BASSE_SAFE": "Tucks {card} away while waiting for the {ace}.",
    "explain.LIBERE_CARTE_BASSE_SAFE_ACE": "Tucks the {card} away.",
    "explain.VIDE_COLONNE": "Empties column {column}: an empty column doubles your move capacity.",
    "explain.CONSTRUIT_SEQUENCE": "Extends the {sequence} sequence.",
    "explain.LIBERE_CELLULE": "Recovers a free cell by putting {card} back on the board.",
    "explain.PLACE_ROI": "A king in an empty column starts a lasting sequence.",
    "explain.PREPARATION": "Sets up a multi-move maneuver.",
    "explain.SUPERMOVE": "Moves {count} cards at once (current capacity: {capacity}).",
    "explain.EVITE_CELLULE": "Moves the card directly onto a column without using a free cell.",
    "explain.AUTOPLAY": "Safe automatic move: no risk of blocking.",
    "explain.DEFAULT": "Useful move to unblock the position.",
    "explain.above": " ({count} cards above it)",
    "explain.above_one": " (1 card above it)",

    # --- Overall plan -------------------------------------------------
    "plan.title": "Game plan",
    "plan.priority_low": "Priority: free the {card} ({where}, {above} cards above it).",
    "plan.priority_low_one": "Priority: free the {card} ({where}, 1 card above it).",
    "plan.priority_low_short": "Priority: free the {card} ({where}).",
    "plan.column_empty": "Column {column} can be emptied in {moves} moves: an empty column is worth more than two cells.",
    "plan.column_empty_one": "Column {column} can be emptied in 1 move: an empty column is worth more than two cells.",
    "plan.blocked_low": "Warning: the {card} is under the {blocker} in column {column}.",
    "plan.king": "The {card} is not at the bottom of column {column}: keep an empty column for it.",
    "plan.king_cell": "The {card} occupies a free cell: it needs an empty column.",
    "plan.supermove": "Current capacity: {capacity} cards per supermove (1 + empty cells) × 2^empty columns.",
    "plan.supermove_one": "Current capacity: 1 card per move (1 + empty cells) × 2^empty columns.",
    "plan.freecell_economy": "Save your free cells: every card placed in a cell must come out sooner or later.",
    "plan.foundation": "Aces and 2s move automatically; do not bury them under high cards.",
    "plan.no_ace": "The remaining aces are buried: clear the cards covering them.",
    "plan.sequence": "The {sequence} sequence in column {column} is ready to move.",
    "plan.more": "… and {count} more point(s) to watch.",
    "plan.summary": "Low cards: {aces} aces, {twos} 2s · {empty_columns} empty column(s) · {empty_cells} free cell(s).",

    # --- Analysis / errors -------------------------------------------
    "mistake.WASTED_REVERSE": "This move undoes the previous one: you just wasted a move.",
    "mistake.WASTED_REVERSE.title": "Wasted move",
    "mistake.WASTED_FREECELL": "This card could have been placed on a column: the free cell is used unnecessarily.",
    "mistake.WASTED_FREECELL.title": "Wasted cell",
    "mistake.CELL_COST": "The position consumes a resource (cell or column) without progressing toward the foundations.",
    "mistake.CELL_COST.title": "Resource cost",
    "mistake.UNSAFE_FOUNDATION": "Non-automatic foundation move: it may remove a card that is still useful.",
    "mistake.UNSAFE_FOUNDATION.title": "Risky foundation move",
    "mistake.POINT_OF_NO_RETURN": "Unsolvable position: no sequence of moves can win anymore. Go back to the last safe move.",
    "mistake.POINT_OF_NO_RETURN.title": "Point of no return",
    "mistake.IMPROBABLE": "The solver found no solution within the time limit: the position may be lost, but this is not proven.",
    "mistake.IMPROBABLE.title": "Doubtful position",
    "mistake.UNKNOWN": "The solver did not conclude within the time limit. This is not proof of unsolvability; you can keep playing or ask for a hint.",
    "mistake.UNKNOWN.title": "Uncertain analysis",
    "mistake.SAFE.title": "Safe move",
    "mistake.SAFE": "No issue detected for this move.",
    "mistake.NO_NET": "No-net mode: no alerts during the game, summary at the end.",

    # --- End of game --------------------------------------------------
    "summary.title": "Game summary",
    "summary.moves": "Moves played: {moves}",
    "summary.solution": "Reference solution: {solution} moves",
    "summary.time": "Time: {time}",
    "summary.hints": "Hints used: {hints}",
    "summary.errors": "Reported errors: {errors}",
    "summary.best": "Best move: {move}",
    "summary.worst": "Most costly move: {move}",
    "summary.turning": "Turning point: move {move}",
    "summary.lesson": "To review: {lesson}",

    # --- Lessons ------------------------------------------------------
    "lessons.title": "Learning path",
    "lessons.locked": "Complete the previous lesson to unlock this one.",
    "lessons.unlocked": "Available",
    "lessons.completed": "Completed",
    "lessons.start": "Start",
    "lessons.review": "Review",
    "lessons.exercise": "Exercise",
    "lessons.application": "Practice deal",
    "lessons.quiz": "Question",
    "lessons.correct": "Correct!",
    "lessons.incorrect": "Not quite. Try again.",

    # --- Statistics ---------------------------------------------------
    "stats.title": "Dashboard",
    "stats.games": "Games played",
    "stats.win_rate": "Win rate",
    "stats.avg_time": "Average time",
    "stats.hints_per_game": "Hints per game",
    "stats.common_errors": "Most common errors",
    "stats.suggested_level": "Suggested level",
    "stats.by_level": "By level",
    "stats.no_data": "No games recorded yet.",
    "stats.suggestion_up": "You are improving: level {level} suggested.",
    "stats.suggestion_down": "Rebuild your confidence: level {level} suggested.",

    # --- Miscellaneous ------------------------------------------------
    "error.invalid_move": "Illegal move.",
    "error.invalid_state": "Invalid position.",
    "error.deal_not_found": "Deal not found.",
    "error.solver_unavailable": "The solver is unavailable.",
    "error.network": "Could not reach the local server.",
}


def t(key: str, **kwargs: object) -> str:
    """Return a formatted display text.

    A missing key returns the key itself so the interface never breaks,
    while making the omission visible.
    """
    template = TEXTS.get(key, key)
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template


def label_text(label: str) -> str:
    """Display label for a coach label."""
    return t(f"label.{label}")


__all__ = ["TEXTS", "label_text", "t"]
