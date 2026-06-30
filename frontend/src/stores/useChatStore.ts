import { create } from 'zustand'
import { ApiError, apiClient } from '../api/client'
import type { ConversationSummary, ConversationMessage, RecommendationTrack } from '../api/client'
import { usePlaybackStore } from './usePlaybackStore'

interface ChatMessageBase {
  id: string
  role: 'user' | 'assistant' | 'system'
}

interface ChatMessageText extends ChatMessageBase {
  type?: 'text' | 'error'
  content: string
}

interface CompanionAction {
  type: string
  label: string
  payload: Record<string, unknown>
}

interface CompanionPayload {
  empathy: string
  reason: string
  actions: CompanionAction[]
}

interface ChatMessageCompanion extends ChatMessageBase {
  type: 'companion'
  content: string
  companion: CompanionPayload
}

interface RecommendationCard {
  id: string
  title: string
  artist: string
  uri?: string
}

interface ChatMessageRecommendations extends ChatMessageBase {
  type: 'recommendations'
  content: string
  recommendations: RecommendationCard[]
}

type ChatMessage = ChatMessageText | ChatMessageCompanion | ChatMessageRecommendations

interface ChatState {
  messages: ChatMessage[]
  pendingInput: string
  isLoading: boolean
  error: string | null
  activeAssistantMessageId: string | null
  streamIntervalId: number | null
  // Conversation history
  conversations: ConversationSummary[]
  conversationsLoading: boolean
  currentConversationId: string | null
  setPendingInput: (value: string) => void
  sendMessage: () => Promise<void>
  sendPresetMessage: (content: string) => Promise<void>
  appendAgentStep: (tool: string) => void
  appendAgentFinal: (text: string) => void
  receiveCompanionMessage: (payload: CompanionPayload) => void
  appendRecommendations: (items: RecommendationCard[]) => void
  triggerAction: (index: number, messageId?: string) => Promise<void>
  clearMessages: () => void
  // Conversation history methods
  loadConversations: () => Promise<void>
  switchConversation: (conversationId: string) => Promise<void>
  startNewConversation: () => Promise<void>
}

const isCompanionResponse = (
  payload: unknown,
): payload is CompanionPayload => {
  if (!payload || typeof payload !== 'object') {
    return false
  }
  const candidate = payload as Record<string, unknown>
  return (
    typeof candidate.empathy === 'string'
    && typeof candidate.reason === 'string'
    && Array.isArray(candidate.actions)
  )
}

const RATE_LIMIT_MESSAGE = '当前请求触发限流，请稍后重试。'

const isRateLimitError = (error: unknown): error is ApiError => {
  if (!(error instanceof ApiError)) {
    return false
  }

  if (error.status === 429) {
    return true
  }

  if (error.code === '1305' || error.code === 'AGENT_PLAN_GLMFALLBACK_FAILED') {
    return true
  }

  return /rate limit|temporarily overloaded/i.test(error.message)
}

export const useChatStore = create<ChatState>()((set, get) => ({
  messages: [],
  pendingInput: '',
  isLoading: false,
  error: null,
  activeAssistantMessageId: null,
  streamIntervalId: null,
  conversations: [],
  conversationsLoading: false,
  currentConversationId: null,
  setPendingInput: (value) => {
    set({ pendingInput: value })
  },
  sendMessage: async () => {
    const content = get().pendingInput.trim()
    await get().sendPresetMessage(content)
  },
  sendPresetMessage: async (content) => {
    const normalized = content.trim()
    if (!normalized) {
      return
    }

    const assistantMessageId = crypto.randomUUID()
    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: crypto.randomUUID(),
          role: 'user',
          content: normalized,
        },
        {
          id: assistantMessageId,
          role: 'assistant',
          content: '',
        },
      ],
      pendingInput: '',
      isLoading: true,
      error: null,
      activeAssistantMessageId: assistantMessageId,
    }))

    try {
      const result = await apiClient.sendAgentCommand(normalized)
      // Track current conversation from server response
      if (result.conversationId) {
        set({ currentConversationId: result.conversationId })
      }
      await get().loadConversations()
      if (Array.isArray(result.recommendations) && result.recommendations.length > 0) {
        const cards = result.recommendations
          .filter((track): track is RecommendationTrack => Boolean(track && typeof track.id === 'string'))
          .map((track) => ({
            id: track.id,
            title: track.name,
            artist: track.artist,
            uri: track.uri,
          }))
        get().appendRecommendations(cards)
      }
      if (isCompanionResponse(result)) {
        get().receiveCompanionMessage(result)
        return
      }
      if (result.finalText && get().isLoading && get().activeAssistantMessageId === assistantMessageId) {
        get().appendAgentFinal(result.finalText)
      }
    } catch (error) {
      if (isRateLimitError(error)) {
        set((state) => ({
          messages: state.messages.map((message) => {
            if (message.id !== assistantMessageId || message.role !== 'assistant') {
              return message
            }
            return {
              ...message,
              type: 'error' as const,
              content: RATE_LIMIT_MESSAGE,
            }
          }),
          isLoading: false,
          error: null,
          activeAssistantMessageId: null,
        }))
        return
      }

      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to send agent command',
        activeAssistantMessageId: null,
      })
    }
  },
  appendAgentStep: (tool) => {
    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: crypto.randomUUID(),
          role: 'system',
          content: `agent step: ${tool}`,
        },
      ],
    }))
  },
  appendAgentFinal: (text) => {
    const state = get()
    if (state.streamIntervalId !== null) {
      window.clearInterval(state.streamIntervalId)
      set({ streamIntervalId: null })
    }

    const targetId = get().activeAssistantMessageId ?? crypto.randomUUID()
    const hasTarget = get().messages.some((message) => message.id === targetId)
    if (!hasTarget) {
      set((current) => ({
        messages: [
          ...current.messages,
          {
            id: targetId,
            role: 'assistant',
            content: '',
          },
        ],
        activeAssistantMessageId: targetId,
        isLoading: true,
        error: null,
      }))
    }

    let index = 0
    const intervalId = window.setInterval(() => {
      index += 1
      const done = index >= text.length
      set((current) => ({
        messages: current.messages.map((message) => {
          if (message.id !== targetId) {
            return message
          }
          return {
            ...message,
            content: text.slice(0, index),
          }
        }),
        isLoading: !done,
        error: null,
        activeAssistantMessageId: done ? null : current.activeAssistantMessageId,
        streamIntervalId: done ? null : current.streamIntervalId,
      }))
      if (done) {
        window.clearInterval(intervalId)
      }
    }, 18)

    set({ streamIntervalId: intervalId })
  },
  receiveCompanionMessage: (payload) => {
    set((state) => {
      const targetId = state.activeAssistantMessageId
      if (!targetId) {
        return {
          messages: [
            ...state.messages,
            {
              id: crypto.randomUUID(),
              role: 'assistant',
              type: 'companion',
              content: '',
              companion: payload,
            },
          ],
          isLoading: false,
          error: null,
          activeAssistantMessageId: null,
        }
      }

      return {
        messages: state.messages.map((message) => {
          if (message.id !== targetId) {
            return message
          }
          return {
            ...message,
            type: 'companion' as const,
            content: '',
            companion: payload,
          }
        }),
        isLoading: false,
        error: null,
        activeAssistantMessageId: null,
      }
    })
  },
  appendRecommendations: (items) => {
    if (!items.length) {
      return
    }
    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: crypto.randomUUID(),
          role: 'system',
          type: 'recommendations',
          content: '',
          recommendations: items,
        },
      ],
    }))
  },
  triggerAction: async (index, messageId) => {
    const messages = get().messages
    const selectedMessage = messageId
      ? messages.find((message) => message.id === messageId)
      : [...messages].reverse().find((message) => message.type === 'companion' && message.role === 'assistant')
    if (!selectedMessage || selectedMessage.type !== 'companion') {
      return
    }
    const action = selectedMessage.companion.actions[index]
    if (!action) {
      return
    }
    if (action.type === 'play_track') {
      const trackId = action.payload.track_id
      if (typeof trackId === 'string' && trackId) {
        await usePlaybackStore.getState().playTrack(trackId)
      }
    }
  },
  clearMessages: () => {
    const state = get()
    if (state.streamIntervalId !== null) {
      window.clearInterval(state.streamIntervalId)
    }
    set({
      messages: [],
      pendingInput: '',
      isLoading: false,
      error: null,
      activeAssistantMessageId: null,
      streamIntervalId: null,
      currentConversationId: null,
    })
  },
  loadConversations: async () => {
    set({ conversationsLoading: true })
    try {
      const result = await apiClient.getConversations()
      set({ conversations: result.items, conversationsLoading: false })
    } catch (error) {
      set({ conversationsLoading: false })
    }
  },
  switchConversation: async (conversationId) => {
    const state = get()
    if (state.streamIntervalId !== null) {
      window.clearInterval(state.streamIntervalId)
    }
    set({ isLoading: false, streamIntervalId: null })

    try {
      const result = await apiClient.getConversationMessages(conversationId)
      const messages: ChatMessage[] = result.messages.map((msg: ConversationMessage) => ({
        id: crypto.randomUUID(),
        role: msg.role as 'user' | 'assistant' | 'system',
        content: msg.content,
      }))
      set({
        messages,
        currentConversationId: conversationId,
        pendingInput: '',
        error: null,
        activeAssistantMessageId: null,
      })
    } catch (error) {
      set({ error: error instanceof Error ? error.message : 'Failed to load conversation' })
    }
  },
  startNewConversation: async () => {
    const state = get()
    if (state.streamIntervalId !== null) {
      window.clearInterval(state.streamIntervalId)
    }
    try {
      const result = await apiClient.createConversation()
      set({
        messages: [],
        pendingInput: '',
        isLoading: false,
        error: null,
        activeAssistantMessageId: null,
        streamIntervalId: null,
        currentConversationId: result.conversationId,
      })
      await get().loadConversations()
    } catch (error) {
      set({ error: error instanceof Error ? error.message : 'Failed to start conversation' })
    }
  },
}))
