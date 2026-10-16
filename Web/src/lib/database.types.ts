// Hand-written to match supabase/migrations/20261016000000_init.sql.
// Regenerate from the live schema with `npm run gen:types` (needs the Supabase CLI + `supabase start`).

export type Json = string | number | boolean | null | { [key: string]: Json | undefined } | Json[]

export type Database = {
  public: {
    Tables: {
      characters: {
        Row: {
          ability_scores: Json
          background_id: string | null
          class_id: string | null
          created_at: string
          data: Json
          edition: string
          id: string
          level: number
          name: string
          species_id: string | null
          updated_at: string
          user_id: string
        }
        Insert: {
          ability_scores?: Json
          background_id?: string | null
          class_id?: string | null
          created_at?: string
          data?: Json
          edition?: string
          id?: string
          level?: number
          name: string
          species_id?: string | null
          updated_at?: string
          user_id?: string
        }
        Update: {
          ability_scores?: Json
          background_id?: string | null
          class_id?: string | null
          created_at?: string
          data?: Json
          edition?: string
          id?: string
          level?: number
          name?: string
          species_id?: string | null
          updated_at?: string
          user_id?: string
        }
        Relationships: []
      }
      profiles: {
        Row: {
          created_at: string
          display_name: string | null
          id: string
        }
        Insert: {
          created_at?: string
          display_name?: string | null
          id: string
        }
        Update: {
          created_at?: string
          display_name?: string | null
          id?: string
        }
        Relationships: []
      }
    }
    Views: { [_ in never]: never }
    Functions: { [_ in never]: never }
    Enums: { [_ in never]: never }
    CompositeTypes: { [_ in never]: never }
  }
}

type PublicTables = Database['public']['Tables']
export type Tables<T extends keyof PublicTables> = PublicTables[T]['Row']
export type TablesInsert<T extends keyof PublicTables> = PublicTables[T]['Insert']
export type TablesUpdate<T extends keyof PublicTables> = PublicTables[T]['Update']
