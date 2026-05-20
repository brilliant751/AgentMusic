import { create } from 'zustand'
import { apiClient, type PlaylistItem, type PlaylistTrackItem } from '../api/client'

const TRACK_PAGE_SIZE = 100

interface PlaylistTrackMeta {
  total: number
  isLoading: boolean
  hasNext: boolean
  hasPrevious: boolean
  nextOffset: number
  previousOffset: number
}

interface PlaylistState {
  items: PlaylistItem[]
  tracksByPlaylistId: Record<string, PlaylistTrackItem[]>
  trackMetaByPlaylistId: Record<string, PlaylistTrackMeta>
  selectedPlaylistId: string | null
  isLoading: boolean
  error: string | null
  loadPlaylists: () => Promise<void>
  loadPlaylistTracks: (playlistId: string, options?: { offset?: number; mode?: 'replace' | 'append' | 'prepend' }) => Promise<void>
  loadNextPlaylistTracks: (playlistId: string) => Promise<void>
  loadPreviousPlaylistTracks: (playlistId: string) => Promise<void>
  selectPlaylist: (playlistId: string) => void
  setPlaylistError: (message: string | null) => void
}

export const usePlaylistStore = create<PlaylistState>()((set, get) => ({
  items: [],
  tracksByPlaylistId: {},
  trackMetaByPlaylistId: {},
  selectedPlaylistId: null,
  isLoading: false,
  error: null,
  loadPlaylists: async () => {
    set({ isLoading: true, error: null })
    try {
      const result = await apiClient.getPlaylists()
      set((state) => ({
        items: result.items,
        isLoading: false,
        error: null,
        selectedPlaylistId: state.selectedPlaylistId ?? result.items[0]?.id ?? null,
      }))
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to load playlists',
      })
    }
  },
  loadPlaylistTracks: async (playlistId, options) => {
    if (!playlistId) return

    const offset = Math.max(0, options?.offset ?? 0)
    const mode = options?.mode ?? 'replace'

    set((state) => ({
      trackMetaByPlaylistId: {
        ...state.trackMetaByPlaylistId,
        [playlistId]: {
          total: state.trackMetaByPlaylistId[playlistId]?.total ?? 0,
          hasNext: state.trackMetaByPlaylistId[playlistId]?.hasNext ?? true,
          hasPrevious: state.trackMetaByPlaylistId[playlistId]?.hasPrevious ?? false,
          nextOffset: state.trackMetaByPlaylistId[playlistId]?.nextOffset ?? TRACK_PAGE_SIZE,
          previousOffset: state.trackMetaByPlaylistId[playlistId]?.previousOffset ?? 0,
          isLoading: true,
        },
      },
      error: null,
    }))

    try {
      const result = await apiClient.getPlaylistTracks(playlistId, TRACK_PAGE_SIZE, offset)
      set((state) => {
        const existing = state.tracksByPlaylistId[playlistId] ?? []
        const merged =
          mode === 'append'
            ? [...existing, ...result.items]
            : mode === 'prepend'
              ? [...result.items, ...existing]
              : result.items

        const deduped = Array.from(new Map(merged.map((track) => [track.uri, track])).values())
        const nextOffset = result.offset + result.items.length
        const previousOffset = Math.max(0, result.offset - result.limit)

        return {
          tracksByPlaylistId: {
            ...state.tracksByPlaylistId,
            [playlistId]: deduped,
          },
          trackMetaByPlaylistId: {
            ...state.trackMetaByPlaylistId,
            [playlistId]: {
              total: result.total,
              hasNext: nextOffset < result.total,
              hasPrevious: result.offset > 0,
              nextOffset,
              previousOffset,
              isLoading: false,
            },
          },
          selectedPlaylistId: playlistId,
          isLoading: false,
          error: null,
        }
      })
    } catch (error) {
      set((state) => ({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to load playlist tracks',
        trackMetaByPlaylistId: {
          ...state.trackMetaByPlaylistId,
          [playlistId]: {
            total: state.trackMetaByPlaylistId[playlistId]?.total ?? 0,
            hasNext: state.trackMetaByPlaylistId[playlistId]?.hasNext ?? true,
            hasPrevious: state.trackMetaByPlaylistId[playlistId]?.hasPrevious ?? false,
            nextOffset: state.trackMetaByPlaylistId[playlistId]?.nextOffset ?? TRACK_PAGE_SIZE,
            previousOffset: state.trackMetaByPlaylistId[playlistId]?.previousOffset ?? 0,
            isLoading: false,
          },
        },
      }))
    }
  },
  loadNextPlaylistTracks: async (playlistId) => {
    const meta = get().trackMetaByPlaylistId[playlistId]
    if (!playlistId || !meta || meta.isLoading || !meta.hasNext) return
    await get().loadPlaylistTracks(playlistId, { offset: meta.nextOffset, mode: 'append' })
  },
  loadPreviousPlaylistTracks: async (playlistId) => {
    const meta = get().trackMetaByPlaylistId[playlistId]
    if (!playlistId || !meta || meta.isLoading || !meta.hasPrevious) return
    await get().loadPlaylistTracks(playlistId, { offset: meta.previousOffset, mode: 'prepend' })
  },
  selectPlaylist: (playlistId) => {
    set({ selectedPlaylistId: playlistId })
    if (!get().tracksByPlaylistId[playlistId]) {
      void get().loadPlaylistTracks(playlistId)
    }
  },
  setPlaylistError: (message) => set({ error: message, isLoading: false }),
}))
