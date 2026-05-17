import type { WsEvent } from './wsClient'
import { useChatStore } from '../stores/useChatStore'
import { usePlaybackStore } from '../stores/usePlaybackStore'
import { useLyricsStore } from '../stores/useLyricsStore'

export function applyRealtimeEvent(event: WsEvent): void {
  if (event.type === 'agent.step') {
    useChatStore.getState().appendAgentStep(event.payload.tool)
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
