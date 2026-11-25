# Local storage

Every client keeps the user's library in one SQLite database with this schema.

- `migrations/NNNN_name.sql`: applied in order, each in a transaction; the last applied number is
  stored in `PRAGMA user_version`. Never edit a migration that has shipped; add a new one.
- Qt (Desktop/Mobile): `Shared/qt/src/library.cpp`, database in the app data folder.
- Web: `Web/src/storage/`, sqlite-wasm with the OPFS SAH-pool VFS (in-memory in tests).

## Settings keys

| Key | Value |
|---|---|
| `author` | `{"id": "<uuid>", "name": "<display name>"}`, created on first run |
| `network` | `{"offline": true, "catalog": "ask", "hub": "ask", "lan": "ask"}`; each feature is `"ask"`, `"allow"` or `"deny"` |
| `dice` | `{"mode": "app"}` or `{"mode": "manual"}`: the default way rolls are made |

## Origins

`origin` records where a row came from: `{"kind": "local"}`, `{"kind": "builtin"}`,
`{"kind": "file", "file": "thorin.aa", "importedAt": "…"}`. Later transports add `lan`,
`catalog` and `hub`.
