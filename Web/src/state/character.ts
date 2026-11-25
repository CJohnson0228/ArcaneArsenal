// The character open in the provisional builder (replaced by the full builder in M2).
// The D&D `build` shape until then: { level, classId, speciesId, backgroundId, abilityScores }.
// Unknown build/state keys are preserved, so newer data survives an edit here.
import { atom } from 'jotai'
import {
  type AbilityKey,
  type AbilityScores,
  classes,
  defaultAbilityScores,
  maxHitPoints,
  proficiencyBonus,
} from '@/rules/srd'
import type { CharacterInput, CharacterRecord, JsonObject } from '@/storage/library'

export interface CharacterDraft {
  record: CharacterRecord | null
  system: string
  name: string
  level: number
  classId: string | null
  speciesId: string | null
  backgroundId: string | null
  abilityScores: AbilityScores
  dirty: boolean
}

export const emptyDraft = (system = 'dnd-5.2'): CharacterDraft => ({
  record: null,
  system,
  name: '',
  level: 1,
  classId: null,
  speciesId: null,
  backgroundId: null,
  abilityScores: defaultAbilityScores(),
  dirty: false,
})

const str = (v: unknown) => (typeof v === 'string' && v ? v : null)
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))

export function recordToDraft(record: CharacterRecord): CharacterDraft {
  const b = record.build
  const scores = (b.abilityScores ?? {}) as Partial<Record<AbilityKey, number>>
  const abilityScores = defaultAbilityScores()
  for (const key of Object.keys(abilityScores) as AbilityKey[]) {
    const v = Number(scores[key] ?? 10)
    abilityScores[key] = clamp(Number.isFinite(v) ? v : 10, 1, 30)
  }
  return {
    record,
    system: record.system,
    name: record.name,
    level: clamp(Number(b.level ?? 1) || 1, 1, 20),
    classId: str(b.classId),
    speciesId: str(b.speciesId),
    backgroundId: str(b.backgroundId),
    abilityScores,
    dirty: false,
  }
}

export function draftToInput(d: CharacterDraft): CharacterInput {
  const build: JsonObject = {
    ...(d.record?.build ?? {}),
    level: d.level,
    classId: d.classId ?? '',
    speciesId: d.speciesId ?? '',
    backgroundId: d.backgroundId ?? '',
    abilityScores: { ...d.abilityScores },
  }
  return {
    ...(d.record ?? {}),
    system: d.system,
    name: d.name,
    build,
    state: d.record?.state ?? {},
    packs: d.record?.packs ?? ['srd-5.2'],
  }
}

/** The character currently open in the builder. */
export const draftAtom = atom<CharacterDraft>(emptyDraft())

export const updateDraftAtom = atom(null, (get, set, patch: Partial<CharacterDraft>) => {
  set(draftAtom, { ...get(draftAtom), ...patch, dirty: true })
})

export const setAbilityScoreAtom = atom(
  null,
  (get, set, { key, value }: { key: AbilityKey; value: number }) => {
    const draft = get(draftAtom)
    set(draftAtom, {
      ...draft,
      abilityScores: { ...draft.abilityScores, [key]: clamp(value || 1, 1, 30) },
      dirty: true,
    })
  },
)

export const proficiencyBonusAtom = atom((get) => proficiencyBonus(get(draftAtom).level))

export const selectedClassAtom = atom((get) => {
  const classId = get(draftAtom).classId
  return classes.find((c) => c.id === classId) ?? null
})

export const maxHitPointsAtom = atom((get) => {
  const cls = get(selectedClassAtom)
  const draft = get(draftAtom)
  return cls ? maxHitPoints(cls.hitDie, draft.level, draft.abilityScores.con) : null
})
