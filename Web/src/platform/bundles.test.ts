// @vitest-environment node
import { beforeEach, describe, expect, it } from 'vitest'
import type { Core } from '@/core'
import { Library } from '@/storage/library'
import { openMemoryDriver } from '@/storage/memoryDriver'
import { loadTestCore } from '@/test/core'
import { exportCharacter, importBundle, inspectBundle, suggestedFileName } from './bundles'

let core: Core
let lib: Library

beforeEach(async () => {
  core = await loadTestCore()
  lib = await Library.open(await openMemoryDriver())
})

describe('bundles', () => {
  it('exports, previews and imports a character from another device', async () => {
    const c = await lib.saveCharacter({
      system: 'dnd-5.2',
      name: 'Shared Hero',
      build: { classId: 'wizard' },
      packs: ['srd-5.2'],
    })
    const { bytes, fileName } = await exportCharacter(lib, core, c.id)
    expect(fileName).toBe('Shared Hero.aa')

    // My own current version: nothing to import.
    let preview = await inspectBundle(lib, core, bytes)
    expect(preview.status).toBe('same')
    expect(preview.canImport).toBe(false)

    // A second device with its own library and author.
    const other = await Library.open(await openMemoryDriver())
    preview = await inspectBundle(other, core, bytes)
    expect(preview.status).toBe('new')
    expect(preview.ownedByMe).toBe(false)
    expect(preview.missing).toEqual([]) // srd-5.2 is built in everywhere
    const result = await importBundle(other, core, bytes, fileName)
    expect(result).toEqual({ id: c.id, kind: 'character' })
    const imported = (await other.character(c.id))!
    expect(imported.build.classId).toBe('wizard')
    expect(imported.origin).toMatchObject({ kind: 'file', file: 'Shared Hero.aa' })
    expect(other.isMine(imported)).toBe(false)
  })

  it('updates a snapshot when a newer revision arrives', async () => {
    const c = await lib.saveCharacter({ system: 'dnd-5.2', name: 'Grows', build: {} })
    const v1 = (await exportCharacter(lib, core, c.id)).bytes
    await lib.saveCharacter({ ...c, build: { level: 2 } })
    const v2 = (await exportCharacter(lib, core, c.id)).bytes

    const other = await Library.open(await openMemoryDriver())
    await importBundle(other, core, v1, 'grows.aa')
    expect((await inspectBundle(other, core, v2)).status).toBe('newer')
    await importBundle(other, core, v2, 'grows.aa')
    expect((await other.character(c.id))?.revision).toBe(2)
    expect((await inspectBundle(other, core, v1)).status).toBe('older')
  })

  it('makes file names safe', () => {
    expect(suggestedFileName('Bad/Name: ?')).toBe('Bad_Name_ _.aa')
    expect(suggestedFileName('   ')).toBe('character.aa')
  })
})
