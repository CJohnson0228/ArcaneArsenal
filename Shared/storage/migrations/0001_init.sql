-- Arcane Arsenal local library, version 1. Applied by every client (Qt: QtSql/SQLite, web:
-- sqlite-wasm). Clients run the numbered files in order inside a transaction and record the
-- number in PRAGMA user_version. Never edit a shipped migration; add the next number instead.
--
-- Conventions (docs/DESIGN.md §7.2, §7.5):
--   * IDs are UUIDs (or slugs for built-in packs); timestamps are ISO 8601 UTC text.
--   * revision goes up by one on every save; it is what imports and sync compare.
--   * owner_id is the author ID of whoever made the item. If it isn't this device's author
--     ID, the row is a read-only snapshot.
--   * Deleting sets deleted_at (a tombstone) and keeps the row, so later sync can see it.
--   * Game-specific data lives in JSON columns whose shape the game app defines.

CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL CHECK (json_valid(value))
);

CREATE TABLE characters (
    id          TEXT PRIMARY KEY,
    system      TEXT NOT NULL,
    name        TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
    owner_id    TEXT NOT NULL,
    owner_name  TEXT NOT NULL DEFAULT '',
    revision    INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    build       TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(build)),
    state       TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(state)),
    packs       TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(packs)),
    origin      TEXT NOT NULL DEFAULT '{"kind":"local"}' CHECK (json_valid(origin)),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE INDEX characters_by_system ON characters (system, updated_at) WHERE deleted_at IS NULL;

-- Content packs and BRP game definitions: built in, downloaded, imported or homebrew.
CREATE TABLE packs (
    id          TEXT PRIMARY KEY,
    system      TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'pack' CHECK (kind IN ('pack', 'game')),
    name        TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
    version     TEXT NOT NULL DEFAULT '',
    owner_id    TEXT NOT NULL,
    owner_name  TEXT NOT NULL DEFAULT '',
    revision    INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    license     TEXT NOT NULL,
    attribution TEXT NOT NULL DEFAULT '',
    manifest    TEXT NOT NULL CHECK (json_valid(manifest)),
    content     TEXT NOT NULL CHECK (json_valid(content)),
    builtin     INTEGER NOT NULL DEFAULT 0 CHECK (builtin IN (0, 1)),
    origin      TEXT NOT NULL DEFAULT '{"kind":"local"}' CHECK (json_valid(origin)),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);

CREATE INDEX packs_by_system ON packs (system) WHERE deleted_at IS NULL;
