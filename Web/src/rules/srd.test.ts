import { describe, expect, it } from 'vitest'
import {
  abilityModifier,
  backgrounds,
  classes,
  formatModifier,
  maxHitPoints,
  proficiencyBonus,
  species,
} from './srd'

describe('SRD 5.2 data', () => {
  it('loads the built-in SRD pack', () => {
    expect(classes).toHaveLength(12)
    expect(species).toHaveLength(9)
    expect(backgrounds).toHaveLength(4)
    const barbarian = classes.find((c) => c.id === 'srd:class/barbarian')
    expect(barbarian?.hitDie).toBe(12)
    expect(barbarian?.savingThrows).toEqual(['str', 'con'])
  })
})

describe('abilityModifier', () => {
  it.each([
    [1, -5],
    [8, -1],
    [9, -1],
    [10, 0],
    [11, 0],
    [15, 2],
    [20, 5],
    [30, 10],
  ])('score %i → %i', (score, mod) => {
    expect(abilityModifier(score)).toBe(mod)
  })

  it('formats with a sign', () => {
    expect(formatModifier(2)).toBe('+2')
    expect(formatModifier(0)).toBe('+0')
    expect(formatModifier(-1)).toBe('-1')
  })
})

describe('proficiencyBonus', () => {
  it.each([
    [1, 2],
    [4, 2],
    [5, 3],
    [9, 4],
    [13, 5],
    [17, 6],
    [20, 6],
  ])('level %i → +%i', (level, bonus) => {
    expect(proficiencyBonus(level)).toBe(bonus)
  })
})

describe('maxHitPoints', () => {
  it('uses max hit die at level 1', () => {
    expect(maxHitPoints(10, 1, 14)).toBe(12) // fighter, CON +2
  })

  it('adds the fixed average per level after 1', () => {
    expect(maxHitPoints(8, 3, 12)).toBe(9 + 2 * 6) // d8, CON +1
  })

  it('gains at least 1 HP per level', () => {
    expect(maxHitPoints(6, 2, 1)).toBe(2)
  })
})
