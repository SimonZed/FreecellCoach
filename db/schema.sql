-- SQLite schema of FreeCell Coach: deals, games, moves, lessons and settings.
-- All dates are stored in ISO-8601 UTC.

CREATE TABLE IF NOT EXISTS deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_key TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL CHECK (source IN ('ms', 'random')),
    number INTEGER,
    seed TEXT,
    level INTEGER NOT NULL DEFAULT 1,
    difficulty_score REAL,
    min_freecells INTEGER,
    initial_state TEXT NOT NULL,
    solution TEXT NOT NULL DEFAULT '[]',
    solver_stats TEXT,
    solution_length INTEGER DEFAULT 0,
    in_pool INTEGER NOT NULL DEFAULT 0,
    used_count INTEGER NOT NULL DEFAULT 0,
    last_used_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_deals_pool ON deals(in_pool, level, used_count, last_used_at);
CREATE INDEX IF NOT EXISTS idx_deals_source ON deals(source, number);

CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_id INTEGER NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    result TEXT CHECK (result IN ('won', 'lost', 'abandoned')),
    moves_count INTEGER NOT NULL DEFAULT 0,
    time_seconds REAL NOT NULL DEFAULT 0,
    hints INTEGER NOT NULL DEFAULT 0,
    full_hints INTEGER NOT NULL DEFAULT 0,
    errors INTEGER NOT NULL DEFAULT 0,
    mode TEXT NOT NULL DEFAULT 'normal',
    level INTEGER,
    suggested_level INTEGER,
    summary TEXT
);

CREATE INDEX IF NOT EXISTS idx_games_deal ON games(deal_id);
CREATE INDEX IF NOT EXISTS idx_games_started ON games(started_at);
CREATE INDEX IF NOT EXISTS idx_games_level ON games(level, result);

CREATE TABLE IF NOT EXISTS moves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    n INTEGER NOT NULL,
    move_json TEXT NOT NULL,
    labels TEXT,
    is_error INTEGER NOT NULL DEFAULT 0,
    error_type TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (game_id, n)
);

CREATE INDEX IF NOT EXISTS idx_moves_game ON moves(game_id, n);
CREATE INDEX IF NOT EXISTS idx_moves_error ON moves(is_error, error_type);

CREATE TABLE IF NOT EXISTS progress (
    lesson_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'locked' CHECK (status IN ('locked', 'available', 'completed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Version 1 of the schema. Later migrations are in db/migrations/.
PRAGMA user_version = 1;
