"""Configuration centrale de FreeCell Coach.

Les paramètres peuvent être surchargés par des variables d'environnement ou
par un fichier ``.env`` à la racine du projet.
"""

from __future__ import annotations

import logging
import os
import shutil
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_VERSION = "1.0.0"


def _resource_root() -> Path:
    """Racine des ressources, y compris dans un exécutable PyInstaller.

    En mode source, c'est le dossier du projet. En mode ``onedir``/``onefile``,
    PyInstaller expose les données dans ``sys._MEIPASS``.
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


BASE_DIR = _resource_root()
DATA_DIR = Path(os.environ.get("FREECELL_DATA_DIR", BASE_DIR / "data")).expanduser().resolve()
DB_PATH = Path(os.environ.get("FREECELL_DB_PATH", DATA_DIR / "freecell.db")).expanduser().resolve()
SEED_DB_PATH = BASE_DIR / "data" / "seed" / "freecell_seed.db"
LOG_PATH = Path(os.environ.get("FREECELL_LOG_PATH", DATA_DIR / "freecell_coach.log")).expanduser().resolve()
LESSONS_DIR = BASE_DIR / "lessons"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


def _load_dotenv() -> None:
    """Charge un éventuel fichier .env sans écraser l'environnement."""
    env_file = BASE_DIR / ".env"
    if not env_file.is_file():
        return
    try:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
    except OSError:
        pass


_load_dotenv()

# Solver -----------------------------------------------------------------
SOLVER_TIME_LIMIT = float(os.environ.get("FREECELL_SOLVER_TIME_LIMIT", "10"))
HINT_TIME_LIMIT = float(os.environ.get("FREECELL_HINT_TIME_LIMIT", "2.2"))
CHECK_TIME_LIMIT = float(os.environ.get("FREECELL_CHECK_TIME_LIMIT", "2.4"))
SOLVER_MAX_STATES = int(os.environ.get("FREECELL_SOLVER_MAX_STATES", "250000"))
PREFER_FC_SOLVE = os.environ.get("FREECELL_PREFER_C_SOLVER", "1") not in ("0", "false", "False")
SOLVER_DEFAULT_FREECELLS = int(os.environ.get("FREECELL_DEFAULT_CELLS", "4"))

# Réservoir de donnes ----------------------------------------------------
POOL_ENABLED = os.environ.get("FREECELL_POOL_ENABLED", "1") not in ("0", "false", "False")
POOL_TARGET_PER_LEVEL = int(os.environ.get("FREECELL_POOL_TARGET", "50"))
POOL_WORKER_INTERVAL = float(os.environ.get("FREECELL_POOL_INTERVAL", "5"))
POOL_MIN_LEVEL = 1
POOL_MAX_LEVEL = 5
POOL_GENERATION_TIME_LIMIT = float(os.environ.get("FREECELL_POOL_SOLVE_TIME", "10"))
POOL_VARIANT_TIME_LIMIT = float(os.environ.get("FREECELL_POOL_VARIANT_TIME", "1.6"))
POOL_RANDOM_RATIO = float(os.environ.get("FREECELL_POOL_RANDOM_RATIO", "0.35"))

# Base de données --------------------------------------------------------
SQLITE_TIMEOUT = float(os.environ.get("FREECELL_SQLITE_TIMEOUT", "10"))

# Serveur ----------------------------------------------------------------
HOST = os.environ.get("FREECELL_HOST", "127.0.0.1")
PORT = int(os.environ.get("FREECELL_PORT", "5000"))
DEBUG = os.environ.get("FREECELL_DEBUG", "0") in ("1", "true", "True")
SECRET_KEY = os.environ.get("FREECELL_SECRET_KEY", "freecell-coach-local-dev")

# Coach ------------------------------------------------------------------
NO_NET_DEFAULT = os.environ.get("FREECELL_NO_NET_DEFAULT", "0") in ("1", "true", "True")
AUTO_PLAY_DEFAULT = os.environ.get("FREECELL_AUTOPLAY_DEFAULT", "1") not in ("0", "false", "False")

# Narration IA optionnelle ----------------------------------------------
OPENROUTER_ENABLED = os.environ.get("OPENROUTER_ENABLED", "0") in ("1", "true", "True")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "openai/gpt-4o-mini")
OPENROUTER_URL = os.environ.get("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")

# Journalisation ---------------------------------------------------------
LOG_LEVEL = os.environ.get("FREECELL_LOG_LEVEL", "INFO").upper()
_LOGGER_CONFIGURED = False


def configure_logging() -> logging.Logger:
    """Configure un journal rotatif, une seule fois par processus."""
    global _LOGGER_CONFIGURED
    logger = logging.getLogger("freecell_coach")
    if _LOGGER_CONFIGURED:
        return logger
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = RotatingFileHandler(
        LOG_PATH, maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(formatter)
    logger.addHandler(console)
    logger.propagate = False
    _LOGGER_CONFIGURED = True
    return logger


def ensure_directories() -> None:
    """Crée les répertoires de données nécessaires."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def ensure_working_database(
    db_path: Path | str | None = None,
    seed_path: Path | str | None = None,
) -> bool:
    """Copie la base seed vers la base de travail si elle est absente.

    La seed reste en lecture seule dans le paquet/le dépôt ; la copie de
    travail est la seule base modifiée par l'application.
    """
    target = Path(db_path) if db_path is not None else DB_PATH
    seed = Path(seed_path) if seed_path is not None else SEED_DB_PATH
    if target.exists() or not seed.is_file():
        return False
    if seed.resolve() == target.resolve():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(seed, target)
    return True
