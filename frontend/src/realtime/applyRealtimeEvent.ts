import type { WsEvent } from './wsClient'
import { useChatStore } from '../stores/useChatStore'
import { usePlaybackStore } from '../stores/usePlaybackStore'
import { useLyricsStore } from '../stores/useLyricsStore'
import { useRecommendationStore } from '../stores/useRecommendationStore'

interface AgentRecommendationTrack {
  id?: unknown
  name?: unknown
  artist?: unknown
  uri?: unknown
}

export function applyRealtimeEvent(event: WsEvent): void {
  if (event.type === 'agent.step') {
    useChatStore.getState().appendAgentStep(event.payload.tool)
    if (event.payload.tool === 'generate_recommendations') {
      const result = event.payload.result as { tracks?: AgentRecommendationTrack[] } | undefined
      const tracks = Array.isArray(result?.tracks)
        ? result.tracks
            .filter((track): track is AgentRecommendationTrack => Boolean(track))
            .map((track, index) => ({
              id: typeof track.id === 'string' ? track.id : `generated-${index}`,
              title: typeof track.name === 'string' ? track.name : 'Untitled',
              artist: typeof track.artist === 'string' ? track.artist : 'Unknown',
              uri: typeof track.uri === 'string' ? track.uri : undefined,
            }))
        : []
      if (tracks.length) {
        useRecommendationStore.getState().setRecommendations(tracks)
        useChatStore.getState().appendRecommendations(tracks)
      }
    }
    return
  }

  if (event.type === 'agent.final') {
    useChatStore.getState().appendAgentFinal(event.payload.text)
    return
  }

  if (event.type === 'playback.updated') {
    usePlaybackStore.getState().applyPlaybackUpdated(event.payload)
    return
  }

  if (event.type === 'lyrics.line_changed') {
    useLyricsStore.getState().applyLineChanged(event.payload.lineIndex)
  }
}
