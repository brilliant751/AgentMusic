import { create } from 'zustand'
import { apiClient, type LyricsPayload } from '../api/client'

interface LyricsLine {
  startMs: number
  endMs: number
  text: string
}

interface LyricsState {
  trackId: string | null
  lines: LyricsLine[]
  currentLineIndex: number
  isLoading: boolean
  error: string | null
  loadCurrentLyrics: () => Promise<void>
  setLyrics: (trackId: string | null, lines: LyricsLine[]) => void
  applyLineChanged: (lineIndex: number) => void
  clearLyrics: () => void
  setLyricsError: (message: string | null) => void
}

const mapLine = (line: LyricsPayload['lines'][number]): LyricsLine => ({
  startMs: line.startMs,
  endMs: line.endMs,
  text: line.text,
})

export const useLyricsStore = create<LyricsState>()((set) => ({
  trackId: null,
  lines: [],
  currentLineIndex: -1,
  isLoading: false,
  error: null,
  loadCurrentLyrics: async () => {
    set({ isLoading: true, error: null })
    try {
      const payload = await apiClient.getCurrentLyrics()
      set({
        trackId: payload.track.id,
        lines: payload.lines.map(mapLine),
        currentLineIndex: -1,
        isLoading: false,
        error: null,
      })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to load lyrics',
      })
    }
  },
  setLyrics: (trackId, lines) => {
    set({ trackId, lines, currentLineIndex: -1, isLoading: false, error: null })
  },
  applyLineChanged: (lineIndex) => {
    set((state) => {
      if (!Number.isFinite(lineIndex) || lineIndex < -1) {
        return { currentLineIndex: -1 }
      }

      const maxIndex = state.lines.length - 1
      if (maxIndex < 0) {
        return { currentLineIndex: -1 }
      }

      return { currentLineIndex: Math.min(Math.floor(lineIndex), maxIndex) }
    })
  },
  clearLyrics: () => {
    set({ trackId: null, lines: [], currentLineIndex: -1, isLoading: false, error: null })
  },
  setLyricsError: (message) => {
    set({ error: message, isLoading: false })
  },
}))
