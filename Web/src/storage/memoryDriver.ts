import sqlite3InitModule from '@sqlite.org/sqlite-wasm'
import { type Oo1Db, runQuery, type SqlDriver, type SqlValue } from './driver'

/** An in-memory database: tests, and environments without a worker. */
export async function openMemoryDriver(): Promise<SqlDriver> {
  const sqlite3 = await sqlite3InitModule()
  const db = new sqlite3.oo1.DB(':memory:') as unknown as Oo1Db
  return {
    persistent: false,
    query: async (sql: string, bind?: SqlValue[]) => runQuery(db, sql, bind),
    script: async (sql: string) => {
      db.exec({ sql })
    },
  }
}
