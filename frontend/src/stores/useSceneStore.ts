import { create } from 'zustand'
import { ApiError, apiClient } from '../api/client'
import { usePlaybackStore } from './usePlaybackStore'
import { useReviewStore } from './useReviewStore'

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
        await usePlaybackStore.getState().sendControl('play', {
          uris: result.tracks.map((t) => t.uri ?? `spotify:track:${t.id}`),
        })
      }
      void useReviewStore.getState().loadDaily()
      set({ activeSceneId: sceneId, isLoading: false, error: null })
    } catch (error) {
      const message =
        error instanceof ApiError && error.code === 'SPOTIFY_NO_ACTIVE_DEVICE'
          ? '未找到可用的 Spotify 播放设备。请先在手机、电脑或网页端打开 Spotify，并开始一次播放后再点击“运动”。'
          : error instanceof Error
            ? error.message
            : 'Failed to activate scene'
      set({
        isLoading: false,
        error: message,
      })
    }
  },

  clearScene: () => {
    set({ activeSceneId: null, error: null })
  },
}))
