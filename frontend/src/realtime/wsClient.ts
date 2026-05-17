export type WsEvent =
  | { type: 'connected' }
  | { type: 'subscribed'; channels: string[] }
  | { type: 'agent.step'; payload: { tool: string; result: unknown } }
  | { type: 'agent.final'; payload: { text: string } }
  | { type: 'playback.updated'; payload: Record<string, unknown> }
  | { type: 'lyrics.line_changed'; payload: { lineIndex: number } }
  | { type: 'system.error'; error: { code: string; message: string } }

export type WsListener = (event: WsEvent) => void

const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? ''

function resolveWsUrl(): string {
  if (!apiBase) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${protocol}//${window.location.host}/ws`
  }

  const base = new URL(apiBase, window.location.origin)
  const protocol = base.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${base.host}/ws`
}

function isWsEvent(value: unknown): value is WsEvent {
  return Boolean(
    value &&
      typeof value === 'object' &&
      'type' in value &&
      typeof (value as { type?: unknown }).type === 'string',
  )
}

export class WsClient {
  private socket: WebSocket | null = null
  private listeners = new Set<WsListener>()

  connect(): void {
    if (this.socket && this.socket.readyState <= WebSocket.OPEN) {
      return
    }

    this.socket = new WebSocket(resolveWsUrl())
    this.socket.onopen = () => {
      this.socket?.send(
        JSON.stringify({ type: 'subscribe', channels: ['playback', 'agent', 'lyrics'] }),
      )
    }
    this.socket.onmessage = (message) => {
      try {
        const parsed = JSON.parse(message.data as string) as unknown
        if (!isWsEvent(parsed)) {
          return
        }
        this.listeners.forEach((listener) => listener(parsed))
      } catch {
        // Ignore malformed messages from server/network layer.
      }
    }
  }

  disconnect(): void {
    this.socket?.close()
    this.socket = null
  }

  onEvent(listener: WsListener): () => void {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }
}

export const wsClient = new WsClient()
