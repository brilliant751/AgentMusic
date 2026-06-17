import { create } from 'zustand'
import { apiClient } from '../api/client'

interface PersonaData {
  language_breakdown: Record<string, number>
  energy_profile: { gentle: number; rhythmic: number; intense: number }
  negative_preferences: string[]
  mood_timeline_7d: Array<{ date: string; primary_mood: string; energy_avg: number }>
  exploration_rate: number
  weekly_delta: Record<string, string>
}

interface PersonaState {
  data: PersonaData | null
  isLoading: boolean
  error: string | null
  isPanelOpen: boolean
  loadPersona: () => Promise<void>
  updateNegativePreferences: (items: string[]) => Promise<void>
  togglePanel: () => void
}

export const usePersonaStore = create<PersonaState>()((set, get) => ({
  data: null,
  isLoading: false,
  error: null,
  isPanelOpen: false,

  loadPersona: async () => {
    set({ isLoading: true, error: null })
    try {
      const data = await apiClient.getPersona()
      set({ data, isLoading: false, error: null })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to load persona',
      })
    }
  },

  updateNegativePreferences: async (items: string[]) => {
    try {
      await apiClient.updateNegativePreferences(items)
      const data = get().data
      if (data) {
        set({ data: { ...data, negative_preferences: items } })
      }
    } catch (error) {
      set({
        error: error instanceof Error ? error.message : 'Failed to update preferences',
      })
    }
  },

  togglePanel: () => {
    set((state) => ({ isPanelOpen: !state.isPanelOpen }))
  },
}))
