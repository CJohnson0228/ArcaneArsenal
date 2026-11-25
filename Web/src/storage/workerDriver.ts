import type { Row, SqlDriver, SqlValue } from './driver'

type OpenResult =
  { persistent: true } | { persistent: false; reason: 'busy' | 'unsupported'; message: string }

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

function startWorker() {
  const worker = new Worker(new URL('./sqlite.worker.ts', import.meta.url), { type: 'module' })
  let nextId = 1
  const pending = new Map<number, { resolve: (v: unknown) => void; reject: (e: Error) => void }>()

  worker.onmessage = (
    event: MessageEvent<{ id: number; ok: boolean; result?: unknown; error?: string }>,
  ) => {
    const { id, ok, result, error } = event.data
    const p = pending.get(id)
    if (!p) return
    pending.delete(id)
    if (ok) p.resolve(result)
    else p.reject(new Error(error))
  }

  const call = <T>(message: Record<string, unknown>) =>
    new Promise<T>((resolve, reject) => {
      const id = nextId++
      pending.set(id, { resolve: resolve as (v: unknown) => void, reject })
      worker.postMessage({ id, ...message })
    })

  return { worker, call }
}

/**
 * The browser driver: talks to sqlite.worker.ts. Call it only while holding the library lock
 * (see acquireLibraryLock), so no other tab has the database open. If the file is still held
 * by the previous page (a fast reload), it retries with a fresh worker before giving up and
 * falling back to memory.
 */
export async function openWorkerDriver(attempts = 10): Promise<SqlDriver> {
  for (let attempt = 1; ; attempt++) {
    const last = attempt >= attempts
    const { worker, call } = startWorker()
    const result = await call<OpenResult>({ op: 'open', allowMemory: last })
    if (result.persistent || last) {
      if (!result.persistent) console.warn(`Library not saved: ${result.message}`)
      return {
        persistent: result.persistent,
        query: (sql: string, bind?: SqlValue[]) => call<Row[]>({ op: 'query', sql, bind }),
        script: (sql: string) => call<void>({ op: 'script', sql }),
      }
    }
    worker.terminate()
    if (result.reason !== 'busy') {
      // OPFS isn't available at all: no point retrying, open in memory straight away.
      return openWorkerDriver(1)
    }
    await sleep(150 * attempt)
  }
}

/**
 * Takes the per-browser library lock for the life of the page, so only one tab opens the
 * database. If another tab has it, `onWaiting` is called and this resolves once that tab closes.
 */
export function acquireLibraryLock(onWaiting: () => void): Promise<void> {
  const locks = navigator.locks
  if (!locks) return Promise.resolve()
  const name = 'arcane-arsenal-library'
  const holdForever = () => new Promise<never>(() => {})
  return new Promise((resolve) => {
    void locks.request(name, { ifAvailable: true }, (lock) => {
      if (lock) {
        resolve()
        return holdForever()
      }
      onWaiting()
      void locks.request(name, () => {
        resolve()
        return holdForever()
      })
      return undefined
    })
  })
}
