-- Migration 002: resume the game in progress, and retire the deals already won.
--
-- 1. deals.won_at: date of the first win. A won deal leaves the pool for good
--    (in_pool = 0) but stays in the table, so it can still be replayed by its
--    number and keeps its statistics.
-- 2. saved_game: at most one row, the game in progress. "data" is the JSON
--    written by GameSession (see saved_game.py). The row disappears with its
--    game when that game ends or is deleted.

ALTER TABLE deals ADD COLUMN won_at TEXT;

UPDATE deals
SET in_pool = 0,
    won_at = (
        SELECT MIN(COALESCE(games.ended_at, games.started_at))
        FROM games
        WHERE games.deal_id = deals.id AND games.result = 'won'
    )
WHERE id IN (SELECT deal_id FROM games WHERE result = 'won');

CREATE TABLE IF NOT EXISTS saved_game (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    data TEXT NOT NULL,
    saved_at TEXT NOT NULL
);
