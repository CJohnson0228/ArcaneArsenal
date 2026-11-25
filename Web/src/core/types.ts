// Shapes shared with the C++ core (Shared/engine) and the bundle format (docs/DESIGN.md §7.5).

export type Rounding = 'down' | 'up' | 'nearest'

export interface RationalValue {
  text: string // "7" or "7/2"
  num: number
  den: number
}

export interface Term {
  label: string
  value: RationalValue
  source: string
}

export interface FormulaResult {
  value: RationalValue
  rounded: number
  terms: Term[]
}

/** A variable for formulas and dice: a whole number, or one with a breakdown label. */
export type Variable = number | { value: number; label?: string; source?: string }
export type Variables = Record<string, Variable>

export interface DiceInfo {
  text: string
  min: number
  max: number
  average: RationalValue | null // null for keep-highest/lowest
}

export interface DiceRoll {
  total: number
  parts: { label: string; rolls: number[]; kept: boolean[]; subtotal: number }[]
}

export type BundleKind = 'character' | 'pack' | 'game' | 'campaign' | 'adventure'

export interface Manifest {
  format: number
  kind: BundleKind
  system: string
  id: string
  name: string
  version?: string
  revision: number
  author: { id: string; name?: string }
  license: string
  attribution?: string
  dependsOn?: { id: string; minRevision?: number }[]
  files: Record<string, string>
  createdAt?: string
  updatedAt?: string
  [extra: string]: unknown
}

export interface Installed {
  revision: number
  authorId: string
  deleted?: boolean
}

export type ImportStatus = 'new' | 'newer' | 'same' | 'older' | 'different-author' | 'restore'

export interface ImportPlan {
  status: ImportStatus
  ownedByMe: boolean
  canImport: boolean
  missing: { id: string; minRevision: number }[]
  notes: string[]
}
