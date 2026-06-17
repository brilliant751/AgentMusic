import { create } from 'zustand'
import { apiClient } from '../api/client'

interface DailyReview {
  date: string
  mood_timeline: Array<{ hour: number; mood: string; energy: number }>
  primary_mood: string
}

interface WeeklyReview {
  week_start: string
  week_end: string
  energy_curve: Array<{ date: string; primary_mood: string; energy_avg: number }>
  top_tracks: Array<{ name: string; artist: string; play_count: number }>
  best_recommendation: { date: string; track: { name: string; artist: string } } | null
  ai_summary: string
}

interface ReviewState {
  daily: DailyReview | null
  weekly: WeeklyReview | null
  isLoadingDaily: boolean
  isLoadingWeekly: boolean
  error: string | null
  loadDaily: () => Promise<void>
  loadWeekly: () => Promise<void>
}

export const useReviewStore = create<ReviewState>()((set) => ({
  daily: null,
  weekly: null,
  isLoadingDaily: false,
  isLoadingWeekly: false,
  error: null,

  loadDaily: async () => {
    set({ isLoadingDaily: true, error: null })
    try {
      const daily = await apiClient.getDailyReview()
      set({ daily, isLoadingDaily: false })
    } catch (error) {
      set({
        isLoadingDaily: false,
        error: error instanceof Error ? error.message : 'Failed to load daily review',
      })
    }
  },

  loadWeekly: async () => {
    set({ isLoadingWeekly: true, error: null })
    try {
      const weekly = await apiClient.getWeeklyReview()
      set({ weekly, isLoadingWeekly: false })
    } catch (error) {
      set({
        isLoadingWeekly: false,
        error: error instanceof Error ? error.message : 'Failed to load weekly review',
      })
    }
  },
}))
