import { create } from 'zustand'
import { apiClient } from '../api/client'
import type { RecommendationHistoryItem as ApiRecommendationHistoryItem } from '../api/client'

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
  historyItems: RecommendationHistoryItem[]
  historyLoading: boolean
  historyError: string | null
  expandedHistoryId: number | null
  setRecommendations: (items: RecommendationItem[]) => void
  clearRecommendations: () => void
  setRecommendationError: (message: string | null) => void
  loadHistory: () => Promise<void>
  toggleExpanded: (id: number) => void
}

interface RecommendationHistoryItem {
  id: number
  title: string
  prompt: string | null
  tracks: RecommendationItem[]
  createdAt: string
}

export const useRecommendationStore = create<RecommendationState>()((set) => ({
  items: [],
  isLoading: false,
  error: null,
  historyItems: [],
  historyLoading: false,
  historyError: null,
  expandedHistoryId: null,
  setRecommendations: (items) => {
    set({ items, isLoading: false, error: null })
  },
  clearRecommendations: () => {
    set({ items: [], isLoading: false, error: null })
  },
  setRecommendationError: (message) => {
    set({ error: message, isLoading: false })
  },
  loadHistory: async () => {
    set({ historyLoading: true, historyError: null })
    try {
      const payload = await apiClient.getRecommendationHistory()
      const historyItems: RecommendationHistoryItem[] = payload.items.map((item: ApiRecommendationHistoryItem) => ({
        id: item.id,
        title: item.title,
        prompt: item.prompt,
        createdAt: item.createdAt,
        tracks: item.tracks.map((track) => ({
          id: track.id,
          title: track.name,
          artist: track.artist,
          uri: track.uri,
        })),
      }))
      set({ historyItems, historyLoading: false, historyError: null })
    } catch (error) {
      set({
        historyLoading: false,
        historyError: error instanceof Error ? error.message : 'Failed to load recommendation history',
      })
    }
  },
  toggleExpanded: (id) => {
    set((state) => ({ expandedHistoryId: state.expandedHistoryId === id ? null : id }))
  },
}))
