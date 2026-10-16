// SRD 5.2 rules data + formulas. Keep formulas in sync with Shared/qt/src/rules.cpp.
import backgroundsJson from '@srd/backgrounds.json'
import classesJson from '@srd/classes.json'
import speciesJson from '@srd/species.json'

export type AbilityKey = 'str' | 'dex' | 'con' | 'int' | 'wis' | 'cha'
export type AbilityScores = Record<AbilityKey, number>

export const ABILITIES: { key: AbilityKey; label: string }[] = [
  { key: 'str', label: 'Strength' },
  { key: 'dex', label: 'Dexterity' },
  { key: 'con', label: 'Constitution' },
  { key: 'int', label: 'Intelligence' },
  { key: 'wis', label: 'Wisdom' },
  { key: 'cha', label: 'Charisma' },
]

export interface CharacterClass {
  id: string
  name: string
  hitDie: number
  primaryAbilities: AbilityKey[]
  primaryAbilityRule: 'any' | 'all'
  savingThrows: AbilityKey[]
}

export interface Species {
  id: string
  name: string
  sizes: string[]
  speed: number
}

export interface Background {
  id: string
  name: string
  abilityScores: AbilityKey[]
  feat: string
  skillProficiencies: string[]
  toolProficiency: string
}

export const EDITION = 'srd-5.2'
export const classes = classesJson as CharacterClass[]
export const species = speciesJson as Species[]
export const backgrounds = backgroundsJson as Background[]

export const defaultAbilityScores = (): AbilityScores => ({
  str: 10,
  dex: 10,
  con: 10,
  int: 10,
  wis: 10,
  cha: 10,
})

export const abilityModifier = (score: number) => Math.floor((score - 10) / 2)

export const formatModifier = (modifier: number) => (modifier >= 0 ? `+${modifier}` : `${modifier}`)

const clampLevel = (level: number) => Math.min(20, Math.max(1, level))

export const proficiencyBonus = (level: number) => 2 + Math.floor((clampLevel(level) - 1) / 4)

/** Max HP at level 1, then the fixed average (hitDie / 2 + 1) per level after. */
export function maxHitPoints(hitDie: number, level: number, constitutionScore: number) {
  const con = abilityModifier(constitutionScore)
  const firstLevel = Math.max(1, hitDie + con)
  const perLevel = Math.max(1, hitDie / 2 + 1 + con)
  return firstLevel + (clampLevel(level) - 1) * perLevel
}
