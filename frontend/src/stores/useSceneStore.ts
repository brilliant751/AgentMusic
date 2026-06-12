import { create } from 'zustand'
import { apiClient } from '../api/client'

interface SceneState {
  activeSceneId: string | null
  isLoading: boolean
  error: string | null
  activateScene: (sceneId: string, mode?: 'replace' | 'queue') => Promise<void>
  clearScene: () => void
}

export const useSceneStore = create<SceneState>()((set) => ({
  activeSceneId: null,
  isLoading: false,
  error: null,

  activateScene: async (sceneId: string, mode: 'replace' | 'queue' = 'replace') => {
    set({ isLoading: true, error: null })
    try {
      const result = await apiClient.activateScene(sceneId, mode)
      if (mode === 'replace' && result.tracks.length > 0) {
        await apiClient.sendPlaybackControl('play', {
          uris: result.tracks.map((t) => t.uri ?? `spotify:track:${t.id}`),
        })
      }
      set({ activeSceneId: sceneId, isLoading: false, error: null })
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to activate scene',
      })
    }
  },

  clearScene: () => {
    set({ activeSceneId: null, error: null })
  },
}))
