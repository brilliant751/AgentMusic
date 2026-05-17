import { create } from 'zustand'
import { apiClient } from '../api/client'

interface RecommendationItem {
  id: string
  title: string
  artist: string
  uri?: string
}

interface RecommendationState {
  items: RecommendationItem[]
  isLoading: boolean
  error: string | null
  generate: (prompt?: string) => Promise<void>
  setRecommendations: (items: RecommendationItem[]) => void
  clearRecommendations: () => void
  setRecommendationError: (message: string | null) => void
}

export const useRecommendationStore = create<RecommendationState>()((set) => ({
  items: [],
  isLoading: false,
  error: null,
  generate: async (prompt) => {
    set({ isLoading: true, error: null })
    try {
      const result = await apiClient.generateRecommendations(prompt)
      set({
        isLoading: false,
        error: null,
        items: result.tracks.map((track) => ({
          id: track.id,
          title: track.name,
          artist: track.artist,
          uri: track.uri,
        })),
      })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to generate recommendations',
      })
    }
  },
  setRecommendations: (items) => {
    set({ items, isLoading: false, error: null })
  },
  clearRecommendations: () => {
    set({ items: [], isLoading: false, error: null })
  },
  setRecommendationError: (message) => {
    set({ error: message, isLoading: false })
  },
}))
