// A minimal async SQL interface, so the library code runs against sqlite-wasm in a browser
// worker (OPFS) and against an in-memory database in tests.

export type SqlValue = string | number | null
export type Row = Record<string, SqlValue>

export interface SqlDriver {
  /** Runs one statement and returns its rows as objects. */
  query(sql: string, bind?: SqlValue[]): Promise<Row[]>
  /** Runs a script of several statements (used for migrations, wrapped in a transaction). */
  script(sql: string): Promise<void>
  /** True when data survives a reload (OPFS available); false for the in-memory fallback. */
  readonly persistent: boolean
}

// What the worker and the in-memory driver both run against an oo1.DB.
export interface Oo1Db {
  exec(options: {
    sql: string
    bind?: SqlValue[]
    rowMode?: 'object'
    returnValue?: 'resultRows'
  }): unknown
}

export function runQuery(db: Oo1Db, sql: string, bind?: SqlValue[]): Row[] {
  return db.exec({ sql, bind, rowMode: 'object', returnValue: 'resultRows' }) as Row[]
}
