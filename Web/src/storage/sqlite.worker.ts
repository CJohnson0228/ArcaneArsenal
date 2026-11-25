// Owns the browser's library database. SQLite runs here, off the main thread, storing its file
// in the Origin Private File System through the SAH-pool VFS (no special server headers needed).
// If OPFS isn't available (some private-browsing modes), it falls back to memory and says so.
import sqlite3InitModule from '@sqlite.org/sqlite-wasm'
import { type Oo1Db, runQuery, type SqlValue } from './driver'

type Request =
  | { id: number; op: 'open'; allowMemory: boolean }
  | { id: number; op: 'query'; sql: string; bind?: SqlValue[] }
  | { id: number; op: 'script'; sql: string }

let db: Oo1Db | null = null

type OpenResult =
  { persistent: true } | { persistent: false; reason: 'busy' | 'unsupported'; message: string }

// With allowMemory false, a failure is reported without opening anything, so the main thread
// can retry with a fresh worker (the VFS can't be reinstalled in the same worker).
async function open(allowMemory: boolean): Promise<OpenResult> {
  const sqlite3 = await sqlite3InitModule()
  try {
    const pool = await sqlite3.installOpfsSAHPoolVfs({ name: 'arcane-arsenal' })
    db = new pool.OpfsSAHPoolDb('/library.sqlite') as unknown as Oo1Db
    return { persistent: true }
  } catch (error) {
    const e = error as Error
    // Another page still holds the file: usually the previous page during a reload.
    const reason = e.name === 'NoModificationAllowedError' ? 'busy' : 'unsupported'
    if (allowMemory) db = new sqlite3.oo1.DB(':memory:') as unknown as Oo1Db
    return { persistent: false, reason, message: `${e.name}: ${e.message}` }
  }
}

self.onmessage = async (event: MessageEvent<Request>) => {
  const req = event.data
  try {
    if (req.op === 'open') {
      self.postMessage({ id: req.id, ok: true, result: await open(req.allowMemory) })
      return
    }
    if (!db) throw new Error('database not open')
    if (req.op === 'query') {
      self.postMessage({ id: req.id, ok: true, result: runQuery(db, req.sql, req.bind) })
    } else {
      db.exec({ sql: req.sql })
      self.postMessage({ id: req.id, ok: true, result: null })
    }
  } catch (error) {
    self.postMessage({ id: req.id, ok: false, error: String((error as Error).message ?? error) })
  }
}
