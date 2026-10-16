import { atom } from 'jotai'
import {
  type AbilityKey,
  type AbilityScores,
  classes,
  defaultAbilityScores,
  maxHitPoints,
  proficiencyBonus,
} from '@/rules/srd'

export interface CharacterDraft {
  id?: string
  name: string
  level: number
  class_id: string | null
  species_id: string | null
  background_id: string | null
  ability_scores: AbilityScores
}

export const emptyDraft = (): CharacterDraft => ({
  name: '',
  level: 1,
  class_id: null,
  species_id: null,
  background_id: null,
  ability_scores: defaultAbilityScores(),
})

/** The character currently open in the builder. */
export const draftAtom = atom<CharacterDraft>(emptyDraft())

export const setAbilityScoreAtom = atom(
  null,
  (get, set, { key, value }: { key: AbilityKey; value: number }) => {
    const draft = get(draftAtom)
    set(draftAtom, { ...draft, ability_scores: { ...draft.ability_scores, [key]: value } })
  },
)

export const proficiencyBonusAtom = atom((get) => proficiencyBonus(get(draftAtom).level))

export const selectedClassAtom = atom((get) => {
  const classId = get(draftAtom).class_id
  return classes.find((c) => c.id === classId) ?? null
})

export const maxHitPointsAtom = atom((get) => {
  const cls = get(selectedClassAtom)
  const draft = get(draftAtom)
  return cls ? maxHitPoints(cls.hitDie, draft.level, draft.ability_scores.con) : null
})
