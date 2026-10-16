import type { Tables, TablesInsert } from '@/lib/database.types'
import { supabase } from '@/lib/supabase'
import { type AbilityScores, defaultAbilityScores, EDITION } from '@/rules/srd'
import type { CharacterDraft } from '@/state/character'

export type CharacterRow = Tables<'characters'>

export function rowToDraft(row: CharacterRow): CharacterDraft {
  return {
    id: row.id,
    name: row.name,
    level: row.level,
    class_id: row.class_id,
    species_id: row.species_id,
    background_id: row.background_id,
    ability_scores: {
      ...defaultAbilityScores(),
      ...(row.ability_scores as Partial<AbilityScores> | null),
    },
  }
}

function draftToInsert(draft: CharacterDraft): TablesInsert<'characters'> {
  return {
    ...(draft.id ? { id: draft.id } : {}),
    name: draft.name,
    edition: EDITION,
    level: draft.level,
    class_id: draft.class_id,
    species_id: draft.species_id,
    background_id: draft.background_id,
    ability_scores: draft.ability_scores,
  }
}

export async function listCharacters(): Promise<CharacterRow[]> {
  const { data, error } = await supabase
    .from('characters')
    .select('*')
    .order('updated_at', { ascending: false })
  if (error) throw error
  return data
}

export async function getCharacter(id: string): Promise<CharacterRow> {
  const { data, error } = await supabase.from('characters').select('*').eq('id', id).single()
  if (error) throw error
  return data
}

export async function saveCharacter(draft: CharacterDraft): Promise<CharacterRow> {
  const { data, error } = await supabase
    .from('characters')
    .upsert(draftToInsert(draft))
    .select()
    .single()
  if (error) throw error
  return data
}

export async function deleteCharacter(id: string): Promise<void> {
  const { error } = await supabase.from('characters').delete().eq('id', id)
  if (error) throw error
}
