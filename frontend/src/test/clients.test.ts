import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiClient } from '../api/client'
import { WsClient } from '../realtime/wsClient'

describe('api client and ws client minimal behaviors', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('calls playback control endpoint with expected payload', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        playback: {
          isPlaying: true,
          progressMs: 0,
          durationMs: 180000,
          volumePercent: 50,
          repeatMode: 'off',
          shuffle: false,
          currentTrack: null,
        },
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    await apiClient.sendPlaybackControl('set_volume', { volumePercent: 77 })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock.mock.calls[0]?.[0]).toBe('http://127.0.0.1:8989/api/v1/playback/control')
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ method: 'POST' })
    expect(fetchMock.mock.calls[0]?.[1]?.body).toBe(
      JSON.stringify({ action: 'set_volume', volumePercent: 77 }),
    )
  })

  it('subscribes to playback/agent/lyrics channels on websocket open', () => {
    vi.stubGlobal('window', {
      location: {
        protocol: 'http:',
        host: 'localhost:5173',
        origin: 'http://localhost:5173',
      },
    })

    class MockWebSocket {
      static instances: MockWebSocket[] = []
      static OPEN = 1
      url: string
      readyState = 0
      onopen: (() => void) | null = null
      onmessage: ((event: { data: string }) => void) | null = null
      sent: string[] = []

      constructor(url: string) {
        this.url = url
        MockWebSocket.instances.push(this)
      }

      send(message: string): void {
        this.sent.push(message)
      }

      close(): void {
        this.readyState = 3
      }
    }

    vi.stubGlobal('WebSocket', MockWebSocket)

    const client = new WsClient()
    client.connect()

    const socket = MockWebSocket.instances[0]
    expect(socket?.url).toBe('ws://127.0.0.1:8989/ws')

    socket?.onopen?.()
    expect(socket?.sent[0]).toBe(
      JSON.stringify({ type: 'subscribe', channels: ['playback', 'agent', 'lyrics'] }),
    )
  })

  it('ignores malformed websocket messages without throwing or notifying listeners', () => {
    vi.stubGlobal('window', {
      location: {
        protocol: 'http:',
        host: 'localhost:5173',
        origin: 'http://localhost:5173',
      },
    })

    class MockWebSocket {
      static instances: MockWebSocket[] = []
      static OPEN = 1
      readyState = 0
      onopen: (() => void) | null = null
      onmessage: ((event: { data: string }) => void) | null = null

      constructor(_url: string) {
        MockWebSocket.instances.push(this)
      }

      send(_message: string): void {}

      close(): void {
        this.readyState = 3
      }
    }

    vi.stubGlobal('WebSocket', MockWebSocket)

    const client = new WsClient()
    const listener = vi.fn()
    client.onEvent(listener)
    client.connect()

    const socket = MockWebSocket.instances[0]
    expect(() => socket?.onmessage?.({ data: '{bad-json' })).not.toThrow()
    expect(() => socket?.onmessage?.({ data: JSON.stringify({ foo: 'bar' }) })).not.toThrow()
    expect(listener).not.toHaveBeenCalled()
  })
})
