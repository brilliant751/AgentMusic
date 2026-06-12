import { create } from 'zustand'
import { apiClient } from '../api/client'

interface SceneState {
  activeSceneId: string | null
  isLoading: boolean
  error: string | null
  activateScene: (sceneId: string) => Promise<void>
  clearScene: () => void
}

export const useSceneStore = create<SceneState>()((set) => ({
  activeSceneId: null,
  isLoading: false,
  error: null,

  activateScene: async (sceneId: string) => {
    set({ isLoading: true, error: null })
    try {
      await apiClient.activateScene(sceneId)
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
