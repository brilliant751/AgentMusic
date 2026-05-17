import { useEffect, useMemo, useState } from 'react'
import './index.css'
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
  const setTrack = usePlaybackStore((state) => state.setTrack)
  const setProgressMs = usePlaybackStore((state) => state.setProgressMs)
  const loadPlaybackState = usePlaybackStore((state) => state.loadPlaybackState)
  const sendControl = usePlaybackStore((state) => state.sendControl)
  const commitSeek = usePlaybackStore((state) => state.commitSeek)

  const recommendationItemsLength = useRecommendationStore((state) => state.items.length)
  const recommendationError = useRecommendationStore((state) => state.error)
  const recommendationIsLoading = useRecommendationStore((state) => state.isLoading)
  const setRecommendations = useRecommendationStore((state) => state.setRecommendations)

  const lyricsLines = useLyricsStore((state) => state.lines)
  const lyricsCurrentLineIndex = useLyricsStore((state) => state.currentLineIndex)
  const lyricsError = useLyricsStore((state) => state.error)
  const lyricsIsLoading = useLyricsStore((state) => state.isLoading)
  const loadCurrentLyrics = useLyricsStore((state) => state.loadCurrentLyrics)

  const [isDraggingSeek, setIsDraggingSeek] = useState(false)
  const [isDictating, setIsDictating] = useState(false)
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
    void loadPlaybackState()
    void loadCurrentLyrics()
  }, [loadPlaybackState, loadCurrentLyrics])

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

  return (
    <div className="app-shell">
      <aside className="panel history-panel">
        <h2>History</h2>
        <p>Login status: {authStatus}</p>
        <p>User: {authUserId ?? 'guest'}</p>
        <button type="button" onClick={() => authLogin('demo-user', 'demo-token')}>
          Mock Login
        </button>
      </aside>

      <main className="panel chat-panel">
        <section>
          <h2>Chat</h2>
          <p>Messages: {chatMessages.length}</p>
          <input
            value={chatPendingInput}
            onChange={(event) => setPendingInput(event.target.value)}
            placeholder="Type a message"
          />
          {speechSupported && (
            <button
              type="button"
              onClick={() => {
                if (isDictating) {
                  speechDictation.stop()
                  return
                }
                speechDictation.start()
              }}
            >
              {isDictating ? 'Stop Mic' : 'Start Mic'}
            </button>
          )}
          <button type="button" onClick={() => void sendMessage()}>
            Send
          </button>
          <div>
            {chatMessages.slice(-4).map((message) => (
              <p key={message.id}>{`${message.role}: ${message.content}`}</p>
            ))}
          </div>
        </section>
        <section>
          <h2>Playlist / Recommendations</h2>
          <p>Items: {recommendationItemsLength}</p>
          <button
            type="button"
            onClick={() =>
              setRecommendations([
                { id: 'track-1', title: 'Song A', artist: 'Artist A' },
                { id: 'track-2', title: 'Song B', artist: 'Artist B' },
              ])
            }
          >
            Mock Recommendations
          </button>
        </section>
      </main>

      <aside className="panel now-playing-panel">
        <h2>Now Playing</h2>
        <p>
          Track: {playbackCurrentTrack ? `${playbackCurrentTrack.title} - ${playbackCurrentTrack.artist}` : 'None'}
        </p>
        <p>
          Progress: {playbackProgressMs} / {playbackDurationMs}
        </p>
        <p>Lyrics lines: {lyricsLines.length}</p>
        <button
          type="button"
          onClick={() =>
            setTrack({ id: 'track-1', title: 'Song A', artist: 'Artist A' })
          }
        >
          Mock Track
        </button>
        <div>
          {lyricsLines.slice(0, 5).map((line, index) => (
            <p key={`${line.startMs}-${line.text}`} style={{ fontWeight: index === lyricsCurrentLineIndex ? 700 : 400 }}>
              {line.text || '(empty line)'}
            </p>
          ))}
        </div>
      </aside>

      <footer className="panel control-bar">
        <h2>Control Bar</h2>
        <button type="button" onClick={() => void sendControl(playbackIsPlaying ? 'pause' : 'play')}>
          {playbackIsPlaying ? 'Pause' : 'Play'}
        </button>
        <button type="button" onClick={() => void sendControl('next')}>
          Next
        </button>
        <button type="button" onClick={() => void sendControl('previous')}>
          Previous
        </button>
        <label>
          Seek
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
        <label>
          Volume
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
        <p>Dragging seek: {isDraggingSeek ? 'yes' : 'no'}</p>
      </footer>

      {(authError || chatError || playbackError || recommendationError || lyricsError) && (
        <div className="status error">Error exists in one or more stores.</div>
      )}

      {(chatIsLoading || playbackIsLoading || recommendationIsLoading || lyricsIsLoading) && (
        <div className="status loading">Loading...</div>
      )}
    </div>
  )
}

export default App
