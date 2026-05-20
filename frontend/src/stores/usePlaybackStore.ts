import { create } from 'zustand'
import { apiClient, type PlaybackAction, type PlaybackState } from '../api/client'

interface Track {
  id: string
  title: string
  artist: string
  imageUrl?: string | null
}

interface PlaybackEventTrack {
  id?: unknown
  name?: unknown
  artists?: unknown
  imageUrl?: unknown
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
  togglePlayPause: () => Promise<void>
  commitSeek: (targetMs: number) => Promise<void>
  applyPlaybackUpdated: (payload: Record<string, unknown>) => void
  setPlaybackError: (message: string | null) => void
  playTrack: (trackId: string) => Promise<void>
}

const clamp = (value: number, min: number, max: number): number => Math.min(max, Math.max(min, value))
const delay = (ms: number): Promise<void> => new Promise((resolve) => window.setTimeout(resolve, ms))

const mapTrack = (state: PlaybackState): Track | null => {
  if (!state.currentTrack) {
    return null
  }

  return {
    id: state.currentTrack.id,
    title: state.currentTrack.name,
    artist: state.currentTrack.artists.join(', '),
    imageUrl: state.currentTrack.imageUrl ?? null,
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
    imageUrl: typeof track.imageUrl === 'string' ? track.imageUrl : null,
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
      const previousTrackId = get().currentTrack?.id ?? null
      const playback = await apiClient.sendPlaybackControl(action, params)
      set(applyPlaybackState(playback))

      // Spotify playback state may lag right after control calls; reconcile briefly.
      if (action === 'play' || action === 'pause') {
        const expectedIsPlaying = action === 'play'
        if (playback.isPlaying !== expectedIsPlaying) {
          for (let attempt = 0; attempt < 3; attempt += 1) {
            await delay(220)
            const latest = await apiClient.getPlaybackState()
            set(applyPlaybackState(latest))
            if (latest.isPlaying === expectedIsPlaying) {
              break
            }
          }
        }
      }

      // Track info can lag after skip/play commands; poll briefly until track changes.
      if (action === 'next' || action === 'previous' || action === 'play') {
        const hasTrackSwitchIntent =
          action !== 'play' || Boolean(params?.offsetUri || params?.contextUri || params?.uris)
        const returnedTrackId = playback.currentTrack?.id ?? null
        if (hasTrackSwitchIntent && previousTrackId && returnedTrackId === previousTrackId) {
          for (let attempt = 0; attempt < 4; attempt += 1) {
            await delay(220)
            const latest = await apiClient.getPlaybackState()
            set(applyPlaybackState(latest))
            const latestTrackId = latest.currentTrack?.id ?? null
            if (latestTrackId && latestTrackId !== previousTrackId) {
              break
            }
          }
        }
      }
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to control playback',
      })
      throw error
    }
  },
  togglePlayPause: async () => {
    const action: PlaybackAction = get().isPlaying ? 'pause' : 'play'
    try {
      await get().sendControl(action)
    } catch {
      // Keep current icon/state unchanged on request failure.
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
  playTrack: async (trackId) => {
    if (!trackId) {
      return
    }
    await get().sendControl('play', { uris: [`spotify:track:${trackId}`] })
  },
}))
