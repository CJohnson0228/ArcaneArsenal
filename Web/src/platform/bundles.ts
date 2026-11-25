// Export, preview and import of .aa bundles: the web twin of Shared/qt/src/bundles.cpp. The
// file format and the import rules come from the shared C++ core.
import type { BundleKind, Core, ImportStatus, Installed, Manifest } from '@/core'
import type { CharacterRecord, Json, JsonObject, Library, PackRecord } from '@/storage/library'
import { nowUtc } from '@/storage/library'

export const MAX_BUNDLE_BYTES = 300 * 1024 * 1024

export interface Preview {
  kind: BundleKind
  kindLabel: string
  id: string
  name: string
  system: string
  author: string
  revision: number
  license: string
  attribution: string
  status: ImportStatus
  ownedByMe: boolean
  canImport: boolean
  supported: boolean
  missing: { id: string; minRevision: number }[]
  notes: string[]
}

const KIND_LABELS: Record<BundleKind, string> = {
  character: 'Character',
  pack: 'Content pack',
  game: 'Game',
  campaign: 'Campaign',
  adventure: 'Adventure',
}

const encoder = new TextEncoder()
const decoder = new TextDecoder()

// Characters that aren't allowed in file names on some systems, plus control characters.
// eslint-disable-next-line no-control-regex
const UNSAFE_FILE_CHARS = /[\\/:*?"<>|\x00-\x1f]/g

export function suggestedFileName(name: string) {
  const safe = name.replace(UNSAFE_FILE_CHARS, '_').trim().slice(0, 80)
  return `${safe || 'character'}.aa`
}

export async function exportCharacter(library: Library, core: Core, id: string) {
  const c = await library.character(id)
  if (!c) throw new Error('That character no longer exists.')
  const dependsOn = await Promise.all(
    c.packs.map(async (p) => ({ id: p, minRevision: (await library.pack(p))?.revision ?? 1 })),
  )
  const manifest: Manifest = {
    format: 1,
    kind: 'character',
    system: c.system,
    id: c.id,
    name: c.name,
    revision: c.revision,
    author: { id: c.owner_id, name: c.owner_name },
    license: 'proprietary', // a player's character: no licence granted beyond sharing it
    dependsOn,
    files: {},
    createdAt: c.created_at,
    updatedAt: c.updated_at,
  }
  const content = { build: c.build, state: c.state, packs: c.packs }
  const bytes = core.writeBundle(manifest, {
    'content.json': encoder.encode(JSON.stringify(content, null, 2)),
  })
  return { bytes, fileName: suggestedFileName(c.name) }
}

async function installed(library: Library, kind: BundleKind, manifest: Manifest) {
  const map: Record<string, Installed> = {}
  const add = (row: CharacterRecord | PackRecord | null) => {
    if (row)
      map[row.id] = { revision: row.revision, authorId: row.owner_id, deleted: !!row.deleted_at }
  }
  add(
    kind === 'character'
      ? await library.character(manifest.id, true)
      : await library.pack(manifest.id, true),
  )
  for (const dep of manifest.dependsOn ?? []) add(await library.pack(dep.id, true))
  return map
}

export async function inspectBundle(
  library: Library,
  core: Core,
  bytes: Uint8Array,
): Promise<Preview> {
  if (bytes.byteLength > MAX_BUNDLE_BYTES)
    throw new Error('The file is too large to be an Arcane Arsenal bundle.')
  const { manifest } = core.readBundle(bytes)
  const supported = manifest.kind === 'character' || manifest.kind === 'pack'
  const plan = core.analyzeImport(
    manifest,
    await installed(library, manifest.kind, manifest),
    library.authorId,
  )
  const notes = [...plan.notes]
  if (!supported)
    notes.unshift(
      `This version of Arcane Arsenal can't import ${KIND_LABELS[manifest.kind].toLowerCase()} bundles yet.`,
    )
  return {
    kind: manifest.kind,
    kindLabel: KIND_LABELS[manifest.kind],
    id: manifest.id,
    name: manifest.name,
    system: manifest.system,
    author: manifest.author.name ?? '',
    revision: manifest.revision,
    license: manifest.license,
    attribution: manifest.attribution ?? '',
    status: plan.status,
    ownedByMe: plan.ownedByMe,
    canImport: plan.canImport && supported && plan.status !== 'same',
    supported,
    missing: plan.missing,
    notes,
  }
}

export async function importBundle(
  library: Library,
  core: Core,
  bytes: Uint8Array,
  fileName: string,
) {
  const preview = await inspectBundle(library, core, bytes)
  if (!preview.canImport) throw new Error(preview.notes[0] ?? 'This bundle can’t be imported.')
  const { manifest, files } = core.readBundle(bytes)

  let content: JsonObject
  try {
    content = JSON.parse(decoder.decode(files['content.json'])) as JsonObject
  } catch {
    throw new Error('content.json isn’t valid JSON.')
  }
  // Same ID by a different author: keep both by giving the import a fresh ID.
  const id = preview.status === 'different-author' ? crypto.randomUUID() : manifest.id
  const now = nowUtc()
  const origin = { kind: 'file', file: fileName, importedAt: now }

  if (manifest.kind === 'character') {
    const build = content.build ?? {}
    if (typeof build !== 'object' || Array.isArray(build) || build === null) {
      throw new Error('The character data in this bundle is damaged.')
    }
    await library.putCharacter({
      id,
      system: manifest.system,
      name: manifest.name,
      owner_id: manifest.author.id,
      owner_name: manifest.author.name ?? '',
      revision: manifest.revision,
      build: build as JsonObject,
      state: (content.state as JsonObject) ?? {},
      packs: ((content.packs as Json[]) ?? []).map(String),
      origin,
      created_at: manifest.createdAt ?? now,
      updated_at: manifest.updatedAt ?? now,
      deleted_at: null,
    })
    library.notify('characters')
  } else {
    await library.putPack({
      id,
      system: manifest.system,
      kind: manifest.kind === 'game' ? 'game' : 'pack',
      name: manifest.name,
      version: manifest.version ?? '',
      owner_id: manifest.author.id,
      owner_name: manifest.author.name ?? '',
      revision: manifest.revision,
      license: manifest.license,
      attribution: manifest.attribution ?? '',
      manifest: manifest as unknown as JsonObject,
      content,
      builtin: false,
      origin,
      created_at: manifest.createdAt ?? now,
      updated_at: manifest.updatedAt ?? now,
      deleted_at: null,
    })
  }
  return { id, kind: manifest.kind }
}
