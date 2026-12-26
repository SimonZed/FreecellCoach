"""Player preferences: default values, validation and reading.

What this module does, exactly: it lists every preference with its default
value, replaces any unknown or invalid value by that default, and reads the
preferences kept in the ``settings`` table of the SQLite database.

The database is the only reliable place for them. The desktop application gets
a different local port at each launch, and the browser storage of the page
depends on that port, so anything kept there is lost at the next launch.
"""

from __future__ import annotations

from typing import Any

import config
from db.repository import Database

TUNE_COUNT = 5
_CHOICES = {
    "theme": ("light", "dark"),
    "hint_level": ("light", "medium", "full"),
}


def default_preferences() -> dict[str, Any]:
    return {
        "theme": "light",
        "animations": True,
        "speed": 1.0,
        "auto_play": config.AUTO_PLAY_DEFAULT,
        "no_net": config.NO_NET_DEFAULT,
        "hint_level": "medium",
        "music": True,
        "tune": 1,
    }


def clean_preferences(data: dict[str, Any]) -> dict[str, Any]:
    """Keep the known preferences that have a valid value."""
    result = default_preferences()
    for key, default in result.items():
        value = data.get(key, default)
        if key in _CHOICES:
            valid = value in _CHOICES[key]
        elif isinstance(default, bool):
            valid = isinstance(value, bool)
        elif key == "speed":
            valid = type(value) in (int, float) and 0.5 <= value <= 3
        else:
            valid = type(value) is int and 1 <= value <= TUNE_COUNT
        if valid:
            result[key] = value
    return result


def load_preferences(database: Database) -> dict[str, Any]:
    saved = database.get_setting("preferences", {})
    return clean_preferences(saved if isinstance(saved, dict) else {})


__all__ = ["TUNE_COUNT", "clean_preferences", "default_preferences", "load_preferences"]
