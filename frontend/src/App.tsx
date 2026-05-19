import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import './index.css'
import { apiClient } from './api/client'
import { applyRealtimeEvent } from './realtime/applyRealtimeEvent'
import { wsClient } from './realtime/wsClient'
import { useAuthStore } from './stores/useAuthStore'
import { useChatStore } from './stores/useChatStore'
import { usePlaybackStore } from './stores/usePlaybackStore'
import { useRecommendationStore } from './stores/useRecommendationStore'
import { useLyricsStore } from './stores/useLyricsStore'
import { createSpeechDictationController, isSpeechDictationSupported } from './utils/speechDictation'

function App() {
  const authStatus = useAuthStore((state) => state.status)
  const authUserId = useAuthStore((state) => state.userId)
  const authError = useAuthStore((state) => state.error)
  const authLogin = useAuthStore((state) => state.login)
  const authSetError = useAuthStore((state) => state.setError)

  const chatMessages = useChatStore((state) => state.messages)
  const chatPendingInput = useChatStore((state) => state.pendingInput)
  const chatError = useChatStore((state) => state.error)
  const chatIsLoading = useChatStore((state) => state.isLoading)
  const setPendingInput = useChatStore((state) => state.setPendingInput)
  const sendMessage = useChatStore((state) => state.sendMessage)

  const playbackCurrentTrack = usePlaybackStore((state) => state.currentTrack)
  const playbackIsPlaying = usePlaybackStore((state) => state.isPlaying)
  const playbackVolume = usePlaybackStore((state) => state.volume)
  const playbackProgressMs = usePlaybackStore((state) => state.progressMs)
  const playbackDurationMs = usePlaybackStore((state) => state.durationMs)
  const playbackError = usePlaybackStore((state) => state.error)
  const playbackIsLoading = usePlaybackStore((state) => state.isLoading)
  const setProgressMs = usePlaybackStore((state) => state.setProgressMs)
  const loadPlaybackState = usePlaybackStore((state) => state.loadPlaybackState)
  const sendControl = usePlaybackStore((state) => state.sendControl)
  const commitSeek = usePlaybackStore((state) => state.commitSeek)

  const recommendationItems = useRecommendationStore((state) => state.items)
  const recommendationError = useRecommendationStore((state) => state.error)
  const recommendationIsLoading = useRecommendationStore((state) => state.isLoading)
  const generateRecommendations = useRecommendationStore((state) => state.generate)

  const lyricsLines = useLyricsStore((state) => state.lines)
  const lyricsCurrentLineIndex = useLyricsStore((state) => state.currentLineIndex)
  const lyricsError = useLyricsStore((state) => state.error)
  const lyricsIsLoading = useLyricsStore((state) => state.isLoading)
  const loadCurrentLyrics = useLyricsStore((state) => state.loadCurrentLyrics)

  const [isDraggingSeek, setIsDraggingSeek] = useState(false)
  const [isDictating, setIsDictating] = useState(false)
  const [recommendationPrompt, setRecommendationPrompt] = useState('')

  const speechSupported = useMemo(() => isSpeechDictationSupported(window), [])

  const speechDictation = useMemo(
    () =>
      createSpeechDictationController(window, {
        onResult: (text) => {
          const currentInput = useChatStore.getState().pendingInput.trim()
          setPendingInput(currentInput ? `${currentInput} ${text}` : text)
        },
        onListeningChange: setIsDictating,
      }),
    [setPendingInput],
  )

  useEffect(() => {
    void (async () => {
      try {
        const me = await apiClient.getMe()
        authLogin(me.user.id, 'cookie-session')
      } catch (error) {
        authSetError(error instanceof Error ? error.message : 'Not authenticated')
      }
    })()
    void loadPlaybackState()
    void loadCurrentLyrics()
  }, [authLogin, authSetError, loadCurrentLyrics, loadPlaybackState])

  useEffect(() => {
    wsClient.connect()
    const unsubscribe = wsClient.onEvent(applyRealtimeEvent)

    return () => {
      speechDictation.stop()
      unsubscribe()
      wsClient.disconnect()
    }
  }, [speechDictation])

  const progressMax = useMemo(() => Math.max(playbackDurationMs, 1), [playbackDurationMs])

  const handleSpotifyConnect = async () => {
    try {
      const result = await apiClient.loginSpotify()
      window.location.href = result.authorizeUrl
    } catch (error) {
      authSetError(error instanceof Error ? error.message : 'Failed to start Spotify login')
    }
  }

  const handleRecommendationSubmit = (event: FormEvent) => {
    event.preventDefault()
    void generateRecommendations(recommendationPrompt.trim() || undefined)
  }

  return (
    <div className="app-shell">
      <header className="hero-card panel">
        <div>
          <p className="eyebrow">AgentMusic</p>
          <h1>Minimal Control. Real Playback.</h1>
          <p className="hero-subtitle">
            GLM agent + Spotify playback + live lyrics in one focused console.
          </p>
        </div>
        <div className="auth-box">
          <p>Status: <strong>{authStatus}</strong></p>
          <p>User: {authUserId ?? 'not connected'}</p>
          <button type="button" onClick={() => void handleSpotifyConnect()}>
            {authStatus === 'authenticated' ? 'Reconnect Spotify' : 'Connect Spotify'}
          </button>
        </div>
      </header>

      <main className="main-grid">
        <section className="panel chat-panel">
          <h2>Agent Chat</h2>
          <div className="chat-log">
            {chatMessages.length === 0 ? <p className="muted">No messages yet.</p> : null}
            {chatMessages.map((message) => (
              <p key={message.id} className={`chat-line ${message.role}`}>
                <span>{message.role}</span>
                {message.content}
              </p>
            ))}
          </div>
          <div className="chat-input-row">
            <input
              value={chatPendingInput}
              onChange={(event) => setPendingInput(event.target.value)}
              placeholder="Ask for playback control or recommendations"
            />
            {speechSupported ? (
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  if (isDictating) {
                    speechDictation.stop()
                    return
                  }
                  speechDictation.start()
                }}
              >
                {isDictating ? 'Stop Mic' : 'Mic'}
              </button>
            ) : null}
            <button type="button" onClick={() => void sendMessage()}>Send</button>
          </div>
        </section>

        <section className="panel player-panel">
          <h2>Now Playing</h2>
          <p className="track-name">{playbackCurrentTrack ? playbackCurrentTrack.title : 'Nothing active'}</p>
          <p className="muted">{playbackCurrentTrack ? playbackCurrentTrack.artist : 'Open Spotify device and start playback'}</p>
          <div className="controls-row">
            <button type="button" onClick={() => void sendControl(playbackIsPlaying ? 'pause' : 'play')}>
              {playbackIsPlaying ? 'Pause' : 'Play'}
            </button>
            <button type="button" className="secondary" onClick={() => void sendControl('previous')}>Prev</button>
            <button type="button" className="secondary" onClick={() => void sendControl('next')}>Next</button>
          </div>
          <label className="range-row">
            <span>Seek</span>
            <input
              type="range"
              min={0}
              max={progressMax}
              value={playbackProgressMs}
              onMouseDown={() => setIsDraggingSeek(true)}
              onMouseUp={() => {
                setIsDraggingSeek(false)
                void commitSeek(playbackProgressMs)
              }}
              onChange={(event) => setProgressMs(Number(event.target.value))}
            />
          </label>
          <label className="range-row">
            <span>Volume</span>
            <input
              type="range"
              min={0}
              max={100}
              value={playbackVolume}
              onChange={(event) => {
                const volumePercent = Number(event.target.value)
                void sendControl('set_volume', { volumePercent })
              }}
            />
          </label>
          <p className="muted">Progress: {playbackProgressMs} / {playbackDurationMs} {isDraggingSeek ? '(dragging)' : ''}</p>
        </section>

        <section className="panel recommendation-panel">
          <h2>Recommendations</h2>
          <form className="recommendation-form" onSubmit={handleRecommendationSubmit}>
            <input
              value={recommendationPrompt}
              onChange={(event) => setRecommendationPrompt(event.target.value)}
              placeholder="Prompt (optional), e.g. late-night city pop"
            />
            <button type="submit">Generate</button>
          </form>
          <div className="recommendation-list">
            {recommendationItems.length === 0 ? <p className="muted">No recommendation set yet.</p> : null}
            {recommendationItems.map((item) => (
              <p key={item.id}>
                <strong>{item.title}</strong>
                <span>{item.artist}</span>
              </p>
            ))}
          </div>
        </section>

        <section className="panel lyrics-panel">
          <h2>Live Lyrics</h2>
          <div className="lyrics-list">
            {lyricsLines.length === 0 ? <p className="muted">No synced lyrics available for current track.</p> : null}
            {lyricsLines.map((line, index) => (
              <p key={`${line.startMs}-${line.text}`} className={index === lyricsCurrentLineIndex ? 'active' : ''}>
                {line.text || '(instrumental)'}
              </p>
            ))}
          </div>
        </section>
      </main>

      {(authError || chatError || playbackError || recommendationError || lyricsError) && (
        <div className="status error">{authError || chatError || playbackError || recommendationError || lyricsError}</div>
      )}

      {(chatIsLoading || playbackIsLoading || recommendationIsLoading || lyricsIsLoading) && (
        <div className="status loading">Syncing...</div>
      )}
    </div>
  )
}

export default App
