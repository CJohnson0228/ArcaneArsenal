import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useServices } from '@/app/services'
import { gameById } from '@/games'
import { importBundle, inspectBundle, MAX_BUNDLE_BYTES, type Preview } from '@/platform/bundles'

const STATUS_TEXT: Record<Preview['status'], string> = {
  new: 'New: you don’t have this yet.',
  newer: 'Update: newer than your copy.',
  same: 'You already have this exact version.',
  older: 'Older than your copy.',
  'different-author':
    'You have a different item with the same ID; this will be added alongside it.',
  restore: 'You deleted this before; importing restores it.',
}

/** The Receive preview (docs/DESIGN.md §7.5 rule 6). Nothing changes until Import. */
export function ReceivePage() {
  const { library, core } = useServices()
  const navigate = useNavigate()
  const [file, setFile] = useState<{ name: string; bytes: Uint8Array } | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function choose(f: File | undefined) {
    setPreview(null)
    setError(null)
    if (!f) return
    if (f.size > MAX_BUNDLE_BYTES) {
      setError('The file is too large to be an Arcane Arsenal bundle.')
      return
    }
    const bytes = new Uint8Array(await f.arrayBuffer())
    setFile({ name: f.name, bytes })
    try {
      setPreview(await inspectBundle(library, core, bytes))
    } catch (e) {
      setError(`This file can’t be opened: ${(e as Error).message}`)
    }
  }

  async function doImport() {
    if (!file) return
    try {
      const { id, kind } = await importBundle(library, core, file.bytes, file.name)
      navigate(kind === 'character' ? `/characters/${id}` : '/')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section className="flex max-w-xl flex-col gap-4">
      <h1 className="font-display text-3xl">Receive</h1>
      <p className="text-stone-400">
        Open a character, pack or campaign file (.aa) that someone shared with you. You’ll see
        what’s in it before anything is added.
      </p>
      <input
        type="file"
        accept=".aa,application/zip,application/octet-stream"
        onChange={(e) => choose(e.target.files?.[0])}
        className="text-sm file:mr-4 file:rounded file:border-0 file:bg-stone-800 file:px-4 file:py-2 file:text-stone-100 hover:file:bg-stone-700"
      />

      {error && <p className="text-red-400">{error}</p>}

      {preview && (
        <div className="flex flex-col gap-2 rounded-lg border border-stone-800 bg-stone-900 p-4">
          <div className="font-display text-2xl text-amber-400">{preview.name}</div>
          <div>
            {preview.kindLabel} for {gameById(preview.system).name} · revision {preview.revision}
          </div>
          <div className="text-stone-400">
            By {preview.ownedByMe ? 'you' : preview.author || 'unknown'} · licence:{' '}
            {preview.license}
          </div>
          <p>{STATUS_TEXT[preview.status]}</p>
          <ul className="list-disc pl-5 text-stone-400">
            {preview.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
          {preview.missing.map((m) => (
            <p key={m.id} className="text-red-400">
              Missing: {m.id} (revision {m.minRevision} or later)
            </p>
          ))}
          {preview.attribution && <p className="text-xs text-stone-500">{preview.attribution}</p>}
          <div className="mt-2 flex justify-end gap-3">
            <button type="button" onClick={() => navigate(-1)} className="px-3 py-2 text-stone-400">
              Cancel
            </button>
            <button
              type="button"
              disabled={!preview.canImport}
              onClick={doImport}
              className="rounded bg-amber-500 px-4 py-2 font-semibold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
            >
              Import
            </button>
          </div>
        </div>
      )}
    </section>
  )
}
