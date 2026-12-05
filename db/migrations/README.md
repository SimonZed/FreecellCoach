# SQLite migrations

The baseline schema is `db/schema.sql` and corresponds to **`PRAGMA user_version = 1`**.
Later changes go in this folder.

## Naming a migration

```text
002_add_example_column.sql
003_create_example_index.sql
004_...
```

- The first three digits are the target version, in ascending order.
- The `001_` prefix is not used: version 1 is the baseline schema.
- A file must not contain `BEGIN` or `COMMIT`: the migrator opens and closes
  the transaction itself and updates `PRAGMA user_version` in the same
  transaction.
- Statements should be idempotent whenever possible
  (`CREATE INDEX IF NOT EXISTS`, etc.) even though a file is normally applied
  only once.

## Example

```sql
-- db/migrations/002_add_example_column.sql
ALTER TABLE deals ADD COLUMN example TEXT;
```

## Startup sequence

`Database.init_schema()` calls `db/migrator.py`:

1. reads `PRAGMA user_version`;
2. refuses the database without any write if its version is newer than the
   one known by the application;
3. backs up the database to `%APPDATA%\FreeCellCoach` before any migration
   (`freecell.db.bak-YYYYMMDD-HHMMSS`), keeping the last 3 backups;
4. applies the baseline schema then each missing migration, one transaction
   per file;
5. only commits a migration version if all of its SQL succeeded.

An error in a migration cancels its contents and leaves the previous version
intact. The backup remains available.

## Testing a migration

Create a test database at version 1, then call:

```python
from pathlib import Path
from db.migrator import migrate

result = migrate(
    Path("my-test-db.db"),
    backup_dir=Path("test-backups"),
    migrations_dir=Path("db/migrations"),
)
```

The automated tests also cover a deliberately failing migration to verify
rollback and backup integrity.
