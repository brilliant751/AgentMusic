import { create } from 'zustand'
import { apiClient } from '../api/client'

interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
}

interface ChatState {
  messages: ChatMessage[]
  pendingInput: string
  isLoading: boolean
  error: string | null
  setPendingInput: (value: string) => void
  sendMessage: () => Promise<void>
  appendAgentStep: (tool: string) => void
  appendAgentFinal: (text: string) => void
  clearMessages: () => void
}

export const useChatStore = create<ChatState>()((set, get) => ({
  messages: [],
  pendingInput: '',
  isLoading: false,
  error: null,
  setPendingInput: (value) => {
    set({ pendingInput: value })
  },
  sendMessage: async () => {
    const content = get().pendingInput.trim()
    if (!content) {
      return
    }

    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: crypto.randomUUID(),
          role: 'user',
          content,
        },
      ],
      pendingInput: '',
      isLoading: true,
      error: null,
    }))

    try {
      const result = await apiClient.sendAgentCommand(content)
      set((state) => ({
        messages: [
          ...state.messages,
          {
            id: crypto.randomUUID(),
            role: 'system',
            content: `accepted:${result.requestId}`,
          },
        ],
        isLoading: false,
      }))
    } catch (error) {
      set({
        isLoading: false,
        error: error instanceof Error ? error.message : 'Failed to send agent command',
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
    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: text,
        },
      ],
      isLoading: false,
      error: null,
    }))
  },
  clearMessages: () => {
    set({ messages: [], pendingInput: '', isLoading: false, error: null })
  },
}))
