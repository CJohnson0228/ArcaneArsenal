// The user's local library, the web twin of Shared/qt/src/library.cpp. Same schema
// (Shared/storage/migrations), same rules (docs/DESIGN.md §7.2, §7.5):
//   * revision goes up on every save; deletes leave tombstones
//   * a record whose owner_id isn't this device's author ID is a read-only snapshot
import builtinPacks from '@shared/data/builtin-packs.json'
import type { Row, SqlDriver, SqlValue } from './driver'

export type Json = null | boolean | number | string | Json[] | { [key: string]: Json }
export type JsonObject = { [key: string]: Json }

export interface Origin {
  kind: 'local' | 'builtin' | 'file' | 'copy' | string
  [key: string]: Json
}

export interface CharacterRecord {
  id: string
  system: string
  name: string
  owner_id: string
  owner_name: string
  revision: number
  build: JsonObject
  state: JsonObject
  packs: string[]
  origin: Origin
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export interface PackRecord {
  id: string
  system: string
  kind: 'pack' | 'game'
  name: string
  version: string
  owner_id: string
  owner_name: string
  revision: number
  license: string
  attribution: string
  manifest: JsonObject
  content: JsonObject
  builtin: boolean
  origin: Origin
  created_at: string
  updated_at: string
  deleted_at: string | null
}

/** What the editor hands to saveCharacter: new (no id) or an existing record. */
export type CharacterInput = Partial<CharacterRecord> & Pick<CharacterRecord, 'system' | 'name'>

export class LibraryError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'LibraryError'
  }
}

const migrations = import.meta.glob<string>('../../../Shared/storage/migrations/*.sql', {
  query: '?raw',
  import: 'default',
  eager: true,
})

const JSON_COLUMNS = new Set(['build', 'state', 'packs', 'origin', 'manifest', 'content'])

export const nowUtc = () => new Date().toISOString()
const newId = () => crypto.randomUUID()

function decode<T>(row: Row): T {
  const out: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(row)) {
    if (JSON_COLUMNS.has(key)) out[key] = JSON.parse(String(value))
    else if (key === 'builtin') out[key] = value === 1
    else out[key] = value
  }
  return out as T
}

export class Library extends EventTarget {
  readonly #db: SqlDriver
  #authorId = ''
  #authorName = ''

  private constructor(db: SqlDriver) {
    super()
    this.#db = db
  }

  /** Opens the library on a driver: applies migrations, creates the author ID, registers built-ins. */
  static async open(db: SqlDriver): Promise<Library> {
    const lib = new Library(db)
    await lib.#migrate()
    await lib.#ensureAuthor()
    await lib.#registerBuiltinPacks()
    return lib
  }

  get persistent() {
    return this.#db.persistent
  }
  get authorId() {
    return this.#authorId
  }
  get authorName() {
    return this.#authorName
  }

  async setAuthorName(name: string) {
    const trimmed = name.trim().slice(0, 100)
    if (trimmed === this.#authorName) return
    this.#authorName = trimmed
    await this.setSetting('author', { id: this.#authorId, name: trimmed })
    this.#changed('author')
  }

  isMine(record: { owner_id: string }) {
    return record.owner_id === this.#authorId
  }

  // --- settings -----------------------------------------------------------------------------

  async setting<T extends Json>(key: string, fallback: T): Promise<T> {
    const rows = await this.#db.query('SELECT value FROM settings WHERE key = ?', [key])
    return rows.length ? (JSON.parse(String(rows[0].value)) as T) : fallback
  }

  async setSetting(key: string, value: Json) {
    await this.#db.query(
      'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value',
      [key, JSON.stringify(value)],
    )
    this.#changed('settings')
  }

  // --- characters ---------------------------------------------------------------------------

  async characters(system: string): Promise<CharacterRecord[]> {
    const rows = await this.#db.query(
      'SELECT * FROM characters WHERE system = ? AND deleted_at IS NULL ORDER BY updated_at DESC',
      [system],
    )
    return rows.map((r) => decode<CharacterRecord>(r))
  }

  async character(id: string, includeDeleted = false): Promise<CharacterRecord | null> {
    const rows = await this.#db.query(
      includeDeleted
        ? 'SELECT * FROM characters WHERE id = ?'
        : 'SELECT * FROM characters WHERE id = ? AND deleted_at IS NULL',
      [id],
    )
    return rows.length ? decode<CharacterRecord>(rows[0]) : null
  }

  /** Creates (no id) or updates a character the user owns. Throws LibraryError. */
  async saveCharacter(input: CharacterInput): Promise<CharacterRecord> {
    const name = input.name.trim()
    if (!name) throw new LibraryError('A character needs a name.')
    if (!input.system) throw new LibraryError('A character needs a game.')
    const now = nowUtc()
    let record: CharacterRecord

    if (!input.id) {
      record = {
        id: newId(),
        system: input.system,
        name,
        owner_id: this.#authorId,
        owner_name: this.#authorName,
        revision: 1,
        build: input.build ?? {},
        state: input.state ?? {},
        packs: input.packs ?? [],
        origin: { kind: 'local' },
        created_at: now,
        updated_at: now,
        deleted_at: null,
      }
    } else {
      const existing = await this.character(input.id)
      if (!existing) throw new LibraryError('That character no longer exists.')
      if (!this.isMine(existing)) {
        throw new LibraryError(
          `This character belongs to ${existing.owner_name || 'someone else'}. Make a copy to edit it.`,
        )
      }
      // Ownership, identity and history come from the stored row, never from the caller.
      record = {
        ...existing,
        name,
        build: input.build ?? existing.build,
        state: input.state ?? existing.state,
        packs: input.packs ?? existing.packs,
        owner_name: this.#authorName,
        revision: existing.revision + 1,
        updated_at: now,
        deleted_at: null,
      }
    }
    await this.putCharacter(record)
    this.#changed('characters')
    return record
  }

  /** Copies any character (typically someone else's snapshot) into a new one the user owns. */
  async duplicateCharacter(id: string): Promise<CharacterRecord> {
    const source = await this.character(id)
    if (!source) throw new LibraryError('That character no longer exists.')
    const now = nowUtc()
    const copy: CharacterRecord = {
      ...source,
      id: newId(),
      name: `${source.name} (copy)`.slice(0, 200),
      owner_id: this.#authorId,
      owner_name: this.#authorName,
      revision: 1,
      origin: { kind: 'copy', of: id, author: source.owner_name },
      created_at: now,
      updated_at: now,
      deleted_at: null,
    }
    await this.putCharacter(copy)
    this.#changed('characters')
    return copy
  }

  /** Tombstones a character. */
  async deleteCharacter(id: string) {
    if (!(await this.character(id))) throw new LibraryError('That character no longer exists.')
    const now = nowUtc()
    await this.#db.query(
      'UPDATE characters SET deleted_at = ?, updated_at = ?, revision = revision + 1 WHERE id = ?',
      [now, now, id],
    )
    this.#changed('characters')
  }

  /** Writes a row exactly as given (imports). */
  async putCharacter(r: CharacterRecord) {
    await this.#db.query(
      `INSERT INTO characters (id, system, name, owner_id, owner_name, revision, build, state,
         packs, origin, created_at, updated_at, deleted_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT (id) DO UPDATE SET system = excluded.system, name = excluded.name,
         owner_id = excluded.owner_id, owner_name = excluded.owner_name, revision = excluded.revision,
         build = excluded.build, state = excluded.state, packs = excluded.packs,
         origin = excluded.origin, created_at = excluded.created_at,
         updated_at = excluded.updated_at, deleted_at = excluded.deleted_at`,
      [
        r.id,
        r.system,
        r.name,
        r.owner_id,
        r.owner_name,
        r.revision,
        JSON.stringify(r.build),
        JSON.stringify(r.state),
        JSON.stringify(r.packs),
        JSON.stringify(r.origin),
        r.created_at,
        r.updated_at,
        r.deleted_at,
      ],
    )
  }

  /** For importers: notify listeners after putCharacter/putPack. */
  notify(what: 'characters' | 'packs') {
    this.#changed(what)
  }

  // --- packs --------------------------------------------------------------------------------

  async packs(system?: string): Promise<PackRecord[]> {
    const rows = system
      ? await this.#db.query(
          'SELECT * FROM packs WHERE system = ? AND deleted_at IS NULL ORDER BY builtin DESC, name',
          [system],
        )
      : await this.#db.query(
          'SELECT * FROM packs WHERE deleted_at IS NULL ORDER BY builtin DESC, name',
        )
    return rows.map((r) => decode<PackRecord>(r))
  }

  async pack(id: string, includeDeleted = false): Promise<PackRecord | null> {
    const rows = await this.#db.query(
      includeDeleted
        ? 'SELECT * FROM packs WHERE id = ?'
        : 'SELECT * FROM packs WHERE id = ? AND deleted_at IS NULL',
      [id],
    )
    return rows.length ? decode<PackRecord>(rows[0]) : null
  }

  async putPack(r: PackRecord) {
    const values: SqlValue[] = [
      r.id,
      r.system,
      r.kind,
      r.name,
      r.version,
      r.owner_id,
      r.owner_name,
      r.revision,
      r.license,
      r.attribution,
      JSON.stringify(r.manifest),
      JSON.stringify(r.content),
      r.builtin ? 1 : 0,
      JSON.stringify(r.origin),
      r.created_at,
      r.updated_at,
      r.deleted_at,
    ]
    await this.#db.query(
      `INSERT INTO packs (id, system, kind, name, version, owner_id, owner_name, revision, license,
         attribution, manifest, content, builtin, origin, created_at, updated_at, deleted_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT (id) DO UPDATE SET system = excluded.system, kind = excluded.kind,
         name = excluded.name, version = excluded.version, owner_id = excluded.owner_id,
         owner_name = excluded.owner_name, revision = excluded.revision, license = excluded.license,
         attribution = excluded.attribution, manifest = excluded.manifest, content = excluded.content,
         builtin = excluded.builtin, origin = excluded.origin, created_at = excluded.created_at,
         updated_at = excluded.updated_at, deleted_at = excluded.deleted_at`,
      values,
    )
    this.#changed('packs')
  }

  // --- internals ----------------------------------------------------------------------------

  #changed(what: string) {
    this.dispatchEvent(new Event(what))
    this.dispatchEvent(new Event('change'))
  }

  async #migrate() {
    const [{ user_version: current }] = await this.#db.query('PRAGMA user_version')
    const files = Object.keys(migrations).sort()
    if (!files.length) throw new LibraryError('No storage migrations were built into the app')
    for (const path of files) {
      const number = Number(path.split('/').pop()!.split('_')[0])
      if (number <= Number(current)) continue
      try {
        await this.#db.script(
          `BEGIN;\n${migrations[path]}\nPRAGMA user_version = ${number};\nCOMMIT;`,
        )
      } catch (error) {
        await this.#db.script('ROLLBACK').catch(() => {})
        throw new LibraryError(`Migration ${path} failed: ${(error as Error).message}`)
      }
    }
  }

  async #ensureAuthor() {
    const author = await this.setting<JsonObject>('author', {})
    this.#authorId = String(author.id ?? '')
    this.#authorName = String(author.name ?? '')
    if (!this.#authorId) {
      this.#authorId = newId()
      await this.setSetting('author', { id: this.#authorId, name: this.#authorName })
    }
  }

  async #registerBuiltinPacks() {
    const { author, packs } = builtinPacks
    for (const b of packs) {
      const existing = await this.pack(b.id, true)
      if (existing && existing.revision >= b.revision) continue
      const now = nowUtc()
      await this.putPack({
        id: b.id,
        system: b.system,
        kind: b.kind as 'pack',
        name: b.name,
        version: b.version,
        owner_id: author.id,
        owner_name: author.name,
        revision: b.revision,
        license: b.license,
        attribution: b.attribution,
        manifest: { ...b, format: 1, author },
        content: {},
        builtin: true,
        origin: { kind: 'builtin' },
        created_at: existing?.created_at ?? now,
        updated_at: now,
        deleted_at: null,
      })
    }
  }
}
