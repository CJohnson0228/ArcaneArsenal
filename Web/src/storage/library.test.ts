// @vitest-environment node
import { beforeEach, describe, expect, it } from 'vitest'
import { Library, LibraryError } from './library'
import { openMemoryDriver } from './memoryDriver'

let lib: Library

beforeEach(async () => {
  lib = await Library.open(await openMemoryDriver())
})

const newCharacter = (name: string) =>
  lib.saveCharacter({
    system: 'dnd-5.2',
    name,
    build: { level: 3, classId: 'fighter' },
    packs: ['srd-5.2'],
  })

describe('Library', () => {
  it('creates an author ID and registers built-in packs with attribution', async () => {
    expect(lib.authorId).toMatch(/^[0-9a-f-]{36}$/)
    const srd = await lib.pack('srd-5.2')
    expect(srd?.license).toBe('CC-BY-4.0')
    expect(srd?.builtin).toBe(true)
    expect(srd?.attribution).toContain('SRD 5.2.1')
  })

  it('keeps settings as JSON', async () => {
    await lib.setSetting('dice', { mode: 'manual' })
    expect(await lib.setting('dice', { mode: 'app' })).toEqual({ mode: 'manual' })
    expect(await lib.setting('missing', 7)).toBe(7)
  })

  it('increments the revision on every save and keeps history fields', async () => {
    await lib.setAuthorName('Chris')
    const first = await newCharacter('Thorin')
    expect(first.revision).toBe(1)
    expect(first.owner_name).toBe('Chris')
    const second = await lib.saveCharacter({ ...first, build: { ...first.build, level: 4 } })
    expect(second.revision).toBe(2)
    expect(second.created_at).toBe(first.created_at)
    expect((await lib.character(first.id))?.build.level).toBe(4)
  })

  it('refuses empty names', async () => {
    await expect(newCharacter('  ')).rejects.toBeInstanceOf(LibraryError)
  })

  it('treats other authors’ characters as read-only snapshots that can be copied', async () => {
    const mine = await newCharacter('Shared')
    await lib.putCharacter({ ...mine, owner_id: 'friend', owner_name: 'Sam' })
    const snapshot = (await lib.character(mine.id))!
    expect(lib.isMine(snapshot)).toBe(false)
    await expect(lib.saveCharacter(snapshot)).rejects.toThrow('Sam')
    const copy = await lib.duplicateCharacter(mine.id)
    expect(copy.owner_id).toBe(lib.authorId)
    expect(copy.origin).toMatchObject({ kind: 'copy', of: mine.id })
  })

  it('leaves tombstones when deleting', async () => {
    const c = await newCharacter('Doomed')
    await lib.deleteCharacter(c.id)
    expect(await lib.character(c.id)).toBeNull()
    const tomb = await lib.character(c.id, true)
    expect(tomb?.deleted_at).toBeTruthy()
    expect(tomb?.revision).toBe(2)
    expect((await lib.characters('dnd-5.2')).map((x) => x.id)).not.toContain(c.id)
  })

  it('notifies listeners', async () => {
    let events = 0
    lib.addEventListener('characters', () => events++)
    await newCharacter('Loud')
    expect(events).toBe(1)
  })
})
