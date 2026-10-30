"""Adaptateur pour le solveur C ``fc-solve`` (Freecell Solver).

Le binaire Windows 64 bits est fourni dans ``vendor/fc-solve`` avec sa
licence MIT/Expat. Sur les autres plateformes, l'adaptateur cherche
``fc-solve`` dans le ``PATH``. Si le binaire est absent, l'application se
rabat sur le solveur Python.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import config
from engine.rules import Move, apply_move, auto_play_safe
from engine.state import State
from solver.solver import SolveResult, SolveStats

_MOVE_RE = re.compile(
    r"^Move (?:a card|(\d+) cards?) from (stack|freecell) (\d+) "
    r"to (stack|freecell|the foundations)(?: (\d+))?$"
)
_STATES_RE = re.compile(r"Total number of states checked is (\d+)\.")
_GENERATED_RE = re.compile(r"This scan generated (\d+) states\.")


def bundled_binary() -> Path | None:
    """Chemin du binaire fourni avec l'application, s'il existe."""
    suffix = ".exe" if os.name == "nt" else ""
    path = config.BASE_DIR / "vendor" / "fc-solve" / f"fc-solve{suffix}"
    return path if path.is_file() else None


def find_binary() -> Path | None:
    """Trouve ``fc-solve`` : variable d'environnement, binaire fourni ou PATH."""
    env_path = os.environ.get("FC_SOLVE_PATH")
    if env_path:
        candidate = Path(env_path)
        if candidate.is_file():
            return candidate
    bundled = bundled_binary()
    if bundled:
        return bundled
    found = shutil.which("fc-solve")
    return Path(found) if found else None


def available() -> bool:
    """Vrai si le solveur C est utilisable sur cette machine."""
    return find_binary() is not None


def state_to_board(state: State) -> str:
    """Sérialise une position au format d'entrée de Freecell Solver."""
    foundations = state.foundations
    lines = [
        f"Foundations: H-{foundations[2]} C-{foundations[0]} "
        f"D-{foundations[1]} S-{foundations[3]}",
        "Freecells:" + (" " + " ".join(card.code for card in state.freecells if card) if any(state.freecells) else ""),
    ]
    for column in state.columns:
        lines.append(": " + " ".join(card.code for card in column))
    return "\n".join(lines) + "\n"


def compact_freecells(state: State) -> State:
    """Alias de ``State.compact_freecells`` conservé pour l'API du solveur."""
    return state.compact_freecells()


def _parse_moves(output: str, start: State) -> tuple[list[Move], State] | None:
    """Traduit la sortie texte de fc-solve en coups du moteur et les rejoue."""
    current = start
    moves: list[Move] = []
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith("Move "):
            continue
        match = _MOVE_RE.match(line)
        if not match:
            return None
        count = int(match.group(1) or 1)
        source = "column" if match.group(2) == "stack" else "freecell"
        source_index = int(match.group(3))
        dest_word = match.group(4)
        dest_index = int(match.group(5) or 0)
        if dest_word == "the foundations":
            if source == "column":
                if not current.columns[source_index]:
                    return None
                suit = current.columns[source_index][-1].suit
            else:
                card = current.freecells[source_index]
                if card is None:
                    return None
                suit = card.suit
            move = Move(source, source_index, "foundation", suit, 1)  # type: ignore[arg-type]
        elif dest_word == "stack":
            move = Move(source, source_index, "column", dest_index, count)  # type: ignore[arg-type]
        else:
            move = Move(source, source_index, "freecell", dest_index, count)  # type: ignore[arg-type]
        try:
            current = apply_move(current, move)
        except Exception:
            return None
        moves.append(move)
    return moves, current


def solve_with_fcsolve(
    state: State,
    *,
    time_limit: float = 10.0,
    freecells_count: int | None = None,
    method: str = "auto",
    extra_args: list[str] | None = None,
) -> SolveResult | None:
    """Résout une position avec fc-solve.

    En mode ``auto``, plusieurs scans complémentaires sont essayés : le
    best-first ``a-star`` est très rapide sur la majorité des donnes, puis
    ``soft-dfs`` et ``random-dfs`` prennent le relais sur les donnes coriaces.
    Chaque solution est rejouée par le moteur Python avant d'être acceptée.

    Returns:
        Un ``SolveResult``, ou ``None`` si le binaire est indisponible.
    """
    binary = find_binary()
    if binary is None:
        return None

    work_state = compact_freecells(state)
    cells = work_state.freecell_capacity if freecells_count is None else freecells_count
    board = state_to_board(work_state)
    deadline = time.monotonic() + max(0.2, time_limit)

    if method != "auto":
        return _run_fcsolve_once(
            binary,
            board,
            work_state,
            cells,
            method,
            deadline,
            extra_args=extra_args,
        )

    # Budgets : a-star d'abord (excellent en moyenne), puis les DFS.
    total = max(0.2, time_limit)
    first_budget = min(1.5, total * 0.55)
    budgets = [first_budget]
    remaining = total - first_budget
    if remaining > 0:
        budgets.append(remaining * 0.65)
        budgets.append(remaining * 0.35)
    last_result: SolveResult | None = None
    for index, scan in enumerate(("a-star", "soft-dfs", "random-dfs")):
        if index >= len(budgets):
            break
        remaining = deadline - time.monotonic()
        if remaining <= 0.05:
            break
        result = _run_fcsolve_once(
            binary,
            board,
            work_state,
            cells,
            scan,
            min(deadline, time.monotonic() + budgets[index]),
            extra_args=extra_args,
        )
        if result is None:
            return None
        last_result = result
        if result.status in ("solved", "unsolvable"):
            return result
    return last_result


def _run_fcsolve_once(
    binary: Path,
    board: str,
    state: State,
    cells: int,
    method: str,
    deadline: float,
    *,
    extra_args: list[str] | None = None,
) -> SolveResult:
    """Exécute un scan fc-solve et convertit sa sortie."""
    args = [
        str(binary),
        "--freecells-num",
        str(cells),
        "--method",
        method,
        "-m",
        "-t",
    ]
    if extra_args:
        args.extend(extra_args)

    env = os.environ.copy()
    env["FREECELL_SOLVER_QUIET"] = "1"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    started = time.monotonic()
    timeout = max(0.1, deadline - started)
    try:
        completed = subprocess.run(
            args,
            input=board.encode("ascii", errors="replace"),
            capture_output=True,
            timeout=timeout,
            env=env,
            creationflags=creationflags,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed = time.monotonic() - started
        output = _decode(exc.stdout) + _decode(exc.stderr)
        stats = SolveStats(
            algorithm=f"fc-solve:{method}",
            elapsed=elapsed,
            timed_out=True,
            expanded=_extract_int(_STATES_RE, output),
            generated=_extract_int(_GENERATED_RE, output),
        )
        return SolveResult(
            status="timeout",
            stats=stats,
            message=f"Délai du solveur C dépassé ({method}).",
        )
    except OSError:
        return SolveResult(status="invalid", message="Impossible d'exécuter fc-solve.")

    elapsed = time.monotonic() - started
    output = _decode(completed.stdout) + _decode(completed.stderr)
    stats = SolveStats(
        algorithm=f"fc-solve:{method}",
        elapsed=elapsed,
        expanded=_extract_int(_STATES_RE, output),
        generated=_extract_int(_GENERATED_RE, output),
    )

    parsed = _parse_moves(output, state)
    if parsed is not None:
        moves, final_state = parsed
        if not final_state.is_won:
            # Certains presets effectuent des montées implicites. On les
            # complète avec l'auto-play sécuritaire du moteur.
            final_state, auto_moves = auto_play_safe(final_state)
            if final_state.is_won:
                moves = moves + auto_moves
        if final_state.is_won:
            stats.max_depth = len(moves)
            return SolveResult(
                status="solved",
                solution=moves,
                stats=stats,
                message=f"Solution trouvée par fc-solve ({method}) en {len(moves)} coups.",
            )

    if "could not solve" in output.lower() or "unsolvable" in output.lower():
        reason = "Insoluble (espace de recherche épuisé par fc-solve)."
        if "exceeded" in output.lower():
            return SolveResult(
                status="limit",
                stats=stats,
                message="Limite d'itérations atteinte : verdict incertain.",
            )
        return SolveResult(status="unsolvable", stats=stats, message=reason)

    if "exceeded" in output.lower():
        return SolveResult(status="limit", stats=stats, message="Limite d'itérations atteinte.")
    return SolveResult(
        status="invalid",
        stats=stats,
        message="Sortie de fc-solve illisible ou solution invalide.",
    )


def _decode(data: bytes | None) -> str:
    if not data:
        return ""
    for encoding in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_int(pattern: re.Pattern[str], text: str) -> int:
    match = pattern.search(text)
    return int(match.group(1)) if match else 0


__all__ = [
    "available",
    "bundled_binary",
    "compact_freecells",
    "find_binary",
    "solve_with_fcsolve",
    "state_to_board",
]
