import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiClient } from '../api/client'
import { applyRealtimeEvent } from '../realtime/applyRealtimeEvent'
import { useChatStore } from '../stores/useChatStore'
import { useLyricsStore } from '../stores/useLyricsStore'
import { usePlaybackStore } from '../stores/usePlaybackStore'
import { useRecommendationStore } from '../stores/useRecommendationStore'

vi.mock('../api/client', async () => {
  const actual = await vi.importActual<typeof import('../api/client')>('../api/client')
  return {
    ...actual,
    apiClient: {
      ...actual.apiClient,
      sendAgentCommand: vi.fn(),
      createConversation: vi.fn(),
      getConversations: vi.fn(),
      sendPlaybackControl: vi.fn(),
      getPlaybackState: vi.fn(),
      getCurrentLyrics: vi.fn(),
      getRecommendationHistory: vi.fn(),
      getPlaylists: vi.fn(),
      getPlaylistTracks: vi.fn(),
    },
  }
})

describe('frontend task10 flows', () => {
  beforeEach(() => {
    useChatStore.setState({
      messages: [],
      pendingInput: '',
      isLoading: false,
      error: null,
      activeAssistantMessageId: null,
      streamIntervalId: null,
      conversations: [],
      conversationsLoading: false,
      currentConversationId: null,
    })
    usePlaybackStore.setState({
      currentTrack: null,
      isPlaying: false,
      volume: 50,
      progressMs: 1_000,
      durationMs: 180_000,
      isLoading: false,
      error: null,
    })
    useLyricsStore.setState({
      trackId: null,
      lines: [],
      currentLineIndex: -1,
      isLoading: false,
      error: null,
    })
    useRecommendationStore.setState({
      items: [],
      isLoading: false,
      error: null,
      historyItems: [],
      historyLoading: false,
      historyError: null,
      expandedHistoryId: null,
    })
    vi.clearAllMocks()
  })

  it('sends agent command through api client', async () => {
    vi.mocked(apiClient.sendAgentCommand).mockResolvedValue({
      requestId: 'req-1',
      conversationId: 'conv-1',
      status: 'accepted',
    })
    vi.mocked(apiClient.getConversations).mockResolvedValue({
      items: [
        {
          id: 'conv-1',
          title: '下一首',
          messageCount: 2,
          startedAt: '2026-06-25T10:00:00Z',
        },
      ],
      total: 1,
    })

    useChatStore.getState().setPendingInput('下一首')
    await useChatStore.getState().sendMessage()

    expect(apiClient.sendAgentCommand).toHaveBeenCalledWith('下一首')
    expect(apiClient.getConversations).toHaveBeenCalledTimes(1)
    expect(useChatStore.getState().messages[0]?.content).toBe('下一首')
  })

  it('creates a persisted conversation when starting a new chat', async () => {
    useChatStore.setState({
      messages: [
        { id: 'm1', role: 'user', content: '旧消息' },
        { id: 'm2', role: 'assistant', content: '旧回复' },
      ],
      currentConversationId: 'conv-old',
    })
    vi.mocked(apiClient.createConversation).mockResolvedValue({
      conversationId: 'conv-new',
      startedAt: '2026-06-25T11:00:00Z',
    })
    vi.mocked(apiClient.getConversations).mockResolvedValue({
      items: [
        {
          id: 'conv-new',
          title: '(empty)',
          messageCount: 0,
          startedAt: '2026-06-25T11:00:00Z',
        },
      ],
      total: 1,
    })

    await useChatStore.getState().startNewConversation()

    expect(apiClient.createConversation).toHaveBeenCalledTimes(1)
    expect(apiClient.getConversations).toHaveBeenCalledTimes(1)
    expect(useChatStore.getState().messages).toEqual([])
    expect(useChatStore.getState().currentConversationId).toBe('conv-new')
    expect(useChatStore.getState().conversations[0]).toMatchObject({
      id: 'conv-new',
      messageCount: 0,
    })
  })

  it('replaces pending assistant bubble with rate limit hint when agent is throttled', async () => {
    vi.mocked(apiClient.sendAgentCommand).mockRejectedValue(
      new ApiError('Both GLM and fallback planner failed. Try again later.', 503, 'AGENT_PLAN_GLMFALLBACK_FAILED'),
    )

    useChatStore.getState().setPendingInput('放一首夜曲')
    await useChatStore.getState().sendMessage()

    const messages = useChatStore.getState().messages
    expect(messages).toHaveLength(2)
    expect(messages[0]).toMatchObject({
      role: 'user',
      content: '放一首夜曲',
    })
    expect(messages[1]).toMatchObject({
      role: 'assistant',
      type: 'error',
      content: '当前请求触发限流，请稍后重试。',
    })
    expect(useChatStore.getState().isLoading).toBe(false)
    expect(useChatStore.getState().activeAssistantMessageId).toBeNull()
    expect(useChatStore.getState().error).toBeNull()
  })

  it('rolls back progress when seek fails', async () => {
    vi.mocked(apiClient.sendPlaybackControl).mockRejectedValue(new Error('seek failed'))

    await usePlaybackStore.getState().commitSeek(20_000)

    expect(apiClient.sendPlaybackControl).toHaveBeenCalledWith('seek_position', { positionMs: 20_000 })
    expect(usePlaybackStore.getState().progressMs).toBe(1_000)
    expect(usePlaybackStore.getState().error).toBe('Seek failed, rolled back')
  })

  it('sends playback control and updates local playback state', async () => {
    vi.mocked(apiClient.sendPlaybackControl).mockResolvedValue({
      isPlaying: true,
      progressMs: 12_345,
      durationMs: 180_000,
      volumePercent: 66,
      repeatMode: 'off',
      shuffle: false,
      currentTrack: {
        id: 'track-1',
        name: 'Mock Track',
        artists: ['Mock Artist'],
      },
    })

    await usePlaybackStore.getState().sendControl('play')

    expect(apiClient.sendPlaybackControl).toHaveBeenCalledWith('play', undefined)
    expect(usePlaybackStore.getState().isPlaying).toBe(true)
    expect(usePlaybackStore.getState().progressMs).toBe(12_345)
    expect(usePlaybackStore.getState().volume).toBe(66)
    expect(usePlaybackStore.getState().currentTrack?.title).toBe('Mock Track')
  })

  it('dispatches play action from companion message', async () => {
    vi.mocked(apiClient.sendPlaybackControl).mockResolvedValue({
      isPlaying: true,
      progressMs: 1_200,
      durationMs: 180_000,
      volumePercent: 66,
      repeatMode: 'off',
      shuffle: false,
      currentTrack: {
        id: '42',
        name: 'Companion Track',
        artists: ['Companion Artist'],
      },
    })

    useChatStore.getState().receiveCompanionMessage({
      empathy: '懂你',
      reason: '先听慢一点',
      actions: [{ type: 'play_track', label: '立即播放', payload: { track_id: '42' } }],
    })

    await useChatStore.getState().triggerAction(0)

    expect(apiClient.sendPlaybackControl).toHaveBeenCalledWith('play', { uris: ['spotify:track:42'] })
    expect(usePlaybackStore.getState().currentTrack?.id).toBe('42')
    expect(usePlaybackStore.getState().isPlaying).toBe(true)
  })

  it('updates current lyric line from ws event', () => {
    useLyricsStore.getState().setLyrics('track-1', [
      { startMs: 0, endMs: 1000, text: 'line0' },
      { startMs: 1000, endMs: 2000, text: 'line1' },
      { startMs: 2000, endMs: 3000, text: 'line2' },
      { startMs: 3000, endMs: 4000, text: 'line3' },
    ])
    applyRealtimeEvent({ type: 'lyrics.line_changed', payload: { lineIndex: 3 } })
    expect(useLyricsStore.getState().currentLineIndex).toBe(3)
  })

  it('dispatches ws agent.step and agent.final into chat store', async () => {
    vi.useFakeTimers()
    applyRealtimeEvent({
      type: 'agent.step',
      payload: { tool: 'next_track', result: { ok: true } },
    })
    applyRealtimeEvent({
      type: 'agent.final',
      payload: { text: '已切换到下一首。' },
    })
    await vi.advanceTimersByTimeAsync(500)

    const messages = useChatStore.getState().messages
    expect(messages[0]?.role).toBe('system')
    expect(messages[0]?.content).toContain('agent step: next_track')
    expect(messages[1]?.role).toBe('assistant')
    expect(messages[1]?.content).toBe('已切换到下一首。')
    vi.useRealTimers()
  })

  it('hydrates recommendation list from generate_recommendations ws step', () => {
    applyRealtimeEvent({
      type: 'agent.step',
      payload: {
        tool: 'generate_recommendations',
        result: {
          tracks: [{ id: 'r1', name: 'Night Drive', artist: 'Neon', uri: 'spotify:track:r1' }],
        },
      },
    })

    const items = useRecommendationStore.getState().items
    expect(items).toHaveLength(1)
    expect(items[0]?.title).toBe('Night Drive')

    const messages = useChatStore.getState().messages
    const recMessage = messages.find((message) => message.type === 'recommendations')
    expect(recMessage).toBeTruthy()
    if (recMessage?.type === 'recommendations') {
      expect(recMessage.recommendations[0]?.title).toBe('Night Drive')
    }
  })

  it('keeps recommendation store agent-driven setters working', () => {
    useRecommendationStore.getState().setRecommendations([
      { id: 'r2', title: 'City Lights', artist: 'Nova', uri: 'spotify:track:r2' },
    ])
    expect(useRecommendationStore.getState().items).toHaveLength(1)
    expect(useRecommendationStore.getState().items[0]?.title).toBe('City Lights')

    useRecommendationStore.getState().setRecommendationError('oops')
    expect(useRecommendationStore.getState().error).toBe('oops')

    useRecommendationStore.getState().clearRecommendations()
    expect(useRecommendationStore.getState().items).toEqual([])
    expect(useRecommendationStore.getState().error).toBeNull()
  })

  it('loads recommendation history and normalizes tracks for account panel', async () => {
    vi.mocked(apiClient.getRecommendationHistory).mockResolvedValue({
      items: [
        {
          id: 100,
          title: 'Night Session',
          prompt: 'late night',
          createdAt: '2026-05-21T09:30:00Z',
          tracks: [{ id: 't-1', name: 'Moonlight', artist: 'Nova', uri: 'spotify:track:t-1' }],
        },
      ],
      total: 1,
    })

    await useRecommendationStore.getState().loadHistory()

    expect(apiClient.getRecommendationHistory).toHaveBeenCalledTimes(1)
    expect(useRecommendationStore.getState().historyItems).toHaveLength(1)
    expect(useRecommendationStore.getState().historyItems[0]?.tracks[0]).toEqual({
      id: 't-1',
      title: 'Moonlight',
      artist: 'Nova',
      uri: 'spotify:track:t-1',
    })
    expect(useRecommendationStore.getState().historyLoading).toBe(false)
    expect(useRecommendationStore.getState().historyError).toBeNull()
  })

  it('sets history error when recommendation history loading fails', async () => {
    vi.mocked(apiClient.getRecommendationHistory).mockRejectedValue(new Error('history failed'))

    await useRecommendationStore.getState().loadHistory()

    expect(useRecommendationStore.getState().historyLoading).toBe(false)
    expect(useRecommendationStore.getState().historyError).toBe('history failed')
  })

  it('toggles expanded recommendation history row', () => {
    useRecommendationStore.getState().toggleExpanded(5)
    expect(useRecommendationStore.getState().expandedHistoryId).toBe(5)

    useRecommendationStore.getState().toggleExpanded(5)
    expect(useRecommendationStore.getState().expandedHistoryId).toBeNull()

    useRecommendationStore.getState().toggleExpanded(7)
    expect(useRecommendationStore.getState().expandedHistoryId).toBe(7)
  })

  it('updates currentTrack when playback.updated contains a new track', () => {
    applyRealtimeEvent({
      type: 'playback.updated',
      payload: {
        currentTrack: {
          id: 'track-next',
          name: 'Mock Next Track',
          artists: ['Mock Artist'],
        },
      },
    })

    expect(usePlaybackStore.getState().currentTrack).toEqual({
      id: 'track-next',
      title: 'Mock Next Track',
      artist: 'Mock Artist',
      imageUrl: null,
    })
  })

  it('clears currentTrack when playback.updated contains currentTrack null', () => {
    usePlaybackStore.setState({
      currentTrack: { id: 'track-1', title: 'Old Track', artist: 'Old Artist' },
      isPlaying: true,
      volume: 50,
      progressMs: 10,
      durationMs: 180000,
      isLoading: false,
      error: null,
    })

    applyRealtimeEvent({
      type: 'playback.updated',
      payload: { currentTrack: null },
    })

    expect(usePlaybackStore.getState().currentTrack).toBeNull()
  })
})
