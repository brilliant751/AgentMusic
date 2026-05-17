import { create } from 'zustand'
import { apiClient, type PlaybackAction, type PlaybackState } from '../api/client'

interface Track {
  id: string
  title: string
  artist: string
}

interface PlaybackEventTrack {
  id?: unknown
  name?: unknown
  artists?: unknown
}

interface PlaybackStoreState {
  currentTrack: Track | null
  isPlaying: boolean
  volume: number
  progressMs: number
  durationMs: number
  isLoading: boolean
  error: string | null
  setTrack: (track: Track) => void
  setProgressMs: (progressMs: number) => void
  loadPlaybackState: () => Promise<void>
  sendControl: (action: PlaybackAction, params?: Record<string, unknown>) => Promise<void>
  commitSeek: (targetMs: number) => Promise<void>
  applyPlaybackUpdated: (payload: Record<string, unknown>) => void
  setPlaybackError: (message: string | null) => void
}

const clamp = (value: number, min: number, max: number): number => Math.min(max, Math.max(min, value))

const mapTrack = (state: PlaybackState): Track | null => {
  if (!state.currentTrack) {
    return null
  }

  return {
    id: state.currentTrack.id,
    title: state.currentTrack.name,
    artist: state.currentTrack.artists.join(', '),
  }
}

const mapEventTrack = (track: PlaybackEventTrack): Track | null => {
  if (typeof track.id !== 'string' || typeof track.name !== 'string') {
    return null
  }

  const artists = Array.isArray(track.artists)
    ? track.artists.filter((artist): artist is string => typeof artist === 'string')
    : []

  return {
    id: track.id,
    title: track.name,
    artist: artists.join(', '),
  }
}

const applyPlaybackState = (playback: PlaybackState): Partial<PlaybackStoreState> => ({
  currentTrack: mapTrack(playback),
  isPlaying: playback.isPlaying,
  volume: playback.volumePercent,
  progressMs: playback.progressMs,
  durationMs: playback.durationMs,
  isLoading: false,
  error: null,
})

export const usePlaybackStore = create<PlaybackStoreState>()((set, get) => ({
  currentTrack: null,
  isPlaying: false,
  volume: 60,
  progressMs: 0,
  durationMs: 180000,
  isLoading: false,
  error: null,
  setTrack: (track) => {
    set({ currentTrack: track, isPlaying: true, isLoading: false, error: null })
  },
  setProgressMs: (progressMs) => {
    set((state) => ({
      progressMs: clamp(progressMs, 0, Math.max(state.durationMs, 0)),
    }))
  },
  loadPlaybackState: async () => {
    set({ isLoading: true, error: null })
    try {
      const playback = await apiClient.getPlaybackState()
      set(applyPlaybackState(playback))
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to load playback state',
      })
    }
  },
  sendControl: async (action, params) => {
    set({ isLoading: true, error: null })
    try {
      const playback = await apiClient.sendPlaybackControl(action, params)
      set(applyPlaybackState(playback))
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to control playback',
      })
      throw error
    }
  },
  commitSeek: async (targetMs) => {
    const previous = get().progressMs
    set((state) => ({ progressMs: clamp(targetMs, 0, state.durationMs), error: null }))
    try {
      await get().sendControl('seek_position', { positionMs: targetMs })
    } catch {
      set({ progressMs: previous, error: 'Seek failed, rolled back' })
    }
  },
  applyPlaybackUpdated: (payload) => {
    set((state) => ({
      ...state,
      isPlaying:
        typeof payload.isPlaying === 'boolean' ? payload.isPlaying : state.isPlaying,
      progressMs:
        typeof payload.progressMs === 'number' ? payload.progressMs : state.progressMs,
      durationMs:
        typeof payload.durationMs === 'number' ? payload.durationMs : state.durationMs,
      volume:
        typeof payload.volumePercent === 'number' ? payload.volumePercent : state.volume,
      currentTrack:
        payload.currentTrack === null
          ? null
          : payload.currentTrack && typeof payload.currentTrack === 'object'
            ? mapEventTrack(payload.currentTrack as PlaybackEventTrack) ?? state.currentTrack
            : state.currentTrack,
    }))
  },
  setPlaybackError: (message) => {
    set({ error: message, isLoading: false })
  },
}))
