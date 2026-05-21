export type PlaybackAction =
  | 'play'
  | 'pause'
  | 'next'
  | 'previous'
  | 'seek_position'
  | 'set_volume'
  | 'set_repeat_mode'
  | 'set_shuffle'

export interface PlaybackTrack {
  id: string
  uri?: string
  name: string
  artists: string[]
  imageUrl?: string | null
}

export interface PlaybackState {
  isPlaying: boolean
  progressMs: number
  durationMs: number
  volumePercent: number
  repeatMode: 'off' | 'track' | 'context'
  shuffle: boolean
  currentTrack: PlaybackTrack | null
}

export interface AgentCommandResponse {
  requestId: string
  conversationId: string
  status: 'accepted'
  finalText?: string
  recommendations?: RecommendationTrack[]
}

export interface AuthMeResponse {
  auth: { connected: boolean }
  user: { id: string }
}

export interface AuthLoginResponse {
  authorizeUrl: string
  state: string
}

export interface LyricsPayload {
  provider: string
  isAvailable: boolean
  track: {
    id: string | null
    title: string | null
    artist: string | null
  }
  lines: Array<{ startMs: number; endMs: number; text: string }>
}

export interface RecommendationTrack {
  id: string
  name: string
  artist: string
  uri?: string
}

export interface RecommendationHistoryItem {
  id: number
  title: string
  prompt: string | null
  tracks: RecommendationTrack[]
  createdAt: string
}

export interface PlaylistItem {
  id: string
  name: string
  uri: string
  description?: string | null
  isPublic?: boolean | null
  isCollaborative?: boolean | null
  ownerName?: string | null
  tracksTotal?: number
  imageUrl?: string | null
}

export interface PlaylistTrackItem {
  id: string
  uri: string
  name: string
  artists: string[]
  durationMs?: number
  imageUrl?: string | null
}

const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? ''

class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  if (!response.ok) {
    const fallbackMessage = `Request failed: ${response.status}`
    const maybeJson = (await response.json().catch(() => null)) as
      | { error?: { message?: string } }
      | null
    throw new ApiError(maybeJson?.error?.message ?? fallbackMessage, response.status)
  }

  return (await response.json()) as T
}

export const apiClient = {
  async getMe(): Promise<AuthMeResponse> {
    return request<AuthMeResponse>('/api/v1/me')
  },

  async loginSpotify(): Promise<AuthLoginResponse> {
    return request<AuthLoginResponse>('/api/v1/auth/login', { method: 'POST' })
  },

  async sendAgentCommand(text: string): Promise<AgentCommandResponse> {
    return request<AgentCommandResponse>('/api/v1/agent/command', {
      method: 'POST',
      body: JSON.stringify({ text }),
    })
  },

  async getPlaybackState(): Promise<PlaybackState> {
    const payload = await request<{ playback: PlaybackState }>('/api/v1/playback/state')
    return payload.playback
  },

  async sendPlaybackControl(
    action: PlaybackAction,
    params?: Partial<{
      positionMs: number
      volumePercent: number
      repeatMode: 'off' | 'track' | 'context'
      shuffle: boolean
      idempotencyKey: string
      contextUri: string
      offsetUri: string
      uris: string[]
    }>,
  ): Promise<PlaybackState> {
    const payload = await request<{ playback: PlaybackState }>('/api/v1/playback/control', {
      method: 'POST',
      body: JSON.stringify({ action, ...(params ?? {}) }),
    })
    return payload.playback
  },

  async getCurrentLyrics(): Promise<LyricsPayload> {
    const payload = await request<{ lyrics: LyricsPayload }>('/api/v1/lyrics/current')
    return payload.lyrics
  },

  async generateRecommendations(prompt?: string): Promise<RecommendationHistoryItem> {
    return request<RecommendationHistoryItem>('/api/v1/recommendations/generate', {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    })
  },

  async getRecommendationHistory(): Promise<{ items: RecommendationHistoryItem[]; total: number }> {
    return request<{ items: RecommendationHistoryItem[]; total: number }>('/api/v1/recommendations/history')
  },

  async getPlaylists(limit = 20, offset = 0): Promise<{ items: PlaylistItem[]; total: number; limit: number; offset: number }> {
    return request<{ items: PlaylistItem[]; total: number; limit: number; offset: number }>(
      `/api/v1/playlists?limit=${limit}&offset=${offset}`,
    )
  },

  async getPlaylistTracks(
    playlistId: string,
    limit = 100,
    offset = 0,
  ): Promise<{ items: PlaylistTrackItem[]; total: number; limit: number; offset: number }> {
    return request<{ items: PlaylistTrackItem[]; total: number; limit: number; offset: number }>(
      `/api/v1/playlists/${playlistId}/tracks?limit=${limit}&offset=${offset}`,
    )
  },
}

export { ApiError }
