// @vitest-environment node
// The shared conformance fixtures, run against the WebAssembly build. The native build runs the
// same files (Shared/engine/tests/fixtures_test.cpp), so both must agree.
import { describe, expect, it } from 'vitest'
import diceFixture from '@shared/fixtures/toolkit/dice.json'
import formulaFixture from '@shared/fixtures/toolkit/formulas.json'
import { loadTestCore } from '@/test/core'
import { CoreError, type Variables } from '.'

const core = await loadTestCore()

interface FormulaCase {
  formula: string
  vars: Variables
  expect?: string
  down?: number
  up?: number
  nearest?: number
  error?: string
}

interface DiceCase {
  notation: string
  vars?: Variables
  text?: string
  min?: number
  max?: number
  average?: string
  error?: string
}

describe('formula fixtures (WebAssembly)', () => {
  it.each(formulaFixture.cases as FormulaCase[])('$formula', (c) => {
    if (c.error) {
      expect(() => core.evaluate(c.formula, c.vars)).toThrow(c.error)
      return
    }
    expect(core.evaluate(c.formula, c.vars).value.text).toBe(c.expect)
    if (c.down !== undefined) expect(core.evaluate(c.formula, c.vars, 'down').rounded).toBe(c.down)
    if (c.up !== undefined) expect(core.evaluate(c.formula, c.vars, 'up').rounded).toBe(c.up)
    if (c.nearest !== undefined)
      expect(core.evaluate(c.formula, c.vars, 'nearest').rounded).toBe(c.nearest)
  })
})

describe('dice fixtures (WebAssembly)', () => {
  it.each(diceFixture.cases as DiceCase[])('$notation', (c) => {
    if (c.error) {
      expect(() => core.diceInfo(c.notation, c.vars)).toThrow(c.error)
      return
    }
    const info = core.diceInfo(c.notation, c.vars)
    expect(info.text).toBe(c.text)
    expect(info.min).toBe(c.min)
    expect(info.max).toBe(c.max)
    if (c.average) expect(info.average?.text).toBe(c.average)
  })
})

describe('core API', () => {
  it('explains formulas with labels', () => {
    const r = core.evaluate('10 + dex + con', { dex: { value: 3, label: 'DEX' }, con: 2 })
    expect(r.rounded).toBe(15)
    expect(r.terms.map((t) => t.label)).toEqual(['10', 'DEX', 'con'])
  })

  it('reports error positions', () => {
    try {
      core.evaluate('1 + * 2')
      expect.unreachable()
    } catch (e) {
      expect(e).toBeInstanceOf(CoreError)
      expect((e as CoreError).position).toBe(4)
    }
  })

  it('replays scripted rolls and rolls randomly in range', () => {
    expect(core.roll('4d6kh3', {}, [2, 6, 1, 5]).total).toBe(13)
    for (let i = 0; i < 50; i++) {
      const t = core.roll('1d20').total
      expect(t).toBeGreaterThanOrEqual(1)
      expect(t).toBeLessThanOrEqual(20)
    }
  })

  it('round-trips a bundle and rejects junk', () => {
    const bytes = core.writeBundle(
      {
        format: 1,
        kind: 'character',
        system: 'dnd-5.2',
        id: 'abc',
        name: 'Thorin',
        revision: 1,
        author: { id: 'me' },
        license: 'proprietary',
        files: {},
      },
      { 'content.json': new TextEncoder().encode('{}') },
    )
    const read = core.readBundle(bytes)
    expect(read.manifest.name).toBe('Thorin')
    expect(new TextDecoder().decode(read.files['content.json'])).toBe('{}')
    expect(() => core.readBundle(new Uint8Array([1, 2, 3]))).toThrow('not a zip')
  })

  it('hashes like the native build', () => {
    expect(core.sha256(new TextEncoder().encode('abc'))).toBe(
      'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    )
  })
})
