import { create } from 'zustand'

interface RecommendationItem {
  id: string
  title: string
  artist: string
}

interface RecommendationState {
  items: RecommendationItem[]
  isLoading: boolean
  error: string | null
  setRecommendations: (items: RecommendationItem[]) => void
  clearRecommendations: () => void
  setRecommendationError: (message: string | null) => void
}

export const useRecommendationStore = create<RecommendationState>()((set) => ({
  items: [],
  isLoading: false,
  error: null,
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
