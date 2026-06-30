import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, UIEvent } from 'react'
import './index.css'
import { apiClient } from './api/client'
import { applyRealtimeEvent } from './realtime/applyRealtimeEvent'
import { wsClient } from './realtime/wsClient'
import { useAuthStore } from './stores/useAuthStore'
import { useChatStore } from './stores/useChatStore'
import { usePlaybackStore } from './stores/usePlaybackStore'
import { useRecommendationStore } from './stores/useRecommendationStore'
import { useLyricsStore } from './stores/useLyricsStore'
import { usePlaylistStore } from './stores/usePlaylistStore'
import { useSceneStore } from './stores/useSceneStore'
import { usePersonaStore } from './stores/usePersonaStore'
import { useReviewStore } from './stores/useReviewStore'
import { createSpeechDictationController, isSpeechDictationSupported } from './utils/speechDictation'
import coverNeonCity from './assets/generated/cover-neon-city.png'
import coverVioletTunnel from './assets/generated/cover-violet-tunnel.png'
import coverCrystalSmoke from './assets/generated/cover-crystal-smoke.png'
import chatBgDeepPurple from './assets/generated/chat-bg-deep-purple.png'

const TRACK_ROW_HEIGHT = 56
const TRACK_OVERSCAN = 6
const GENERATED_COVERS = [coverNeonCity, coverVioletTunnel, coverCrystalSmoke]
const CHAT_PRESET_PROMPTS = ['你能为我做什么', '介绍一下你自己', '我想听周杰伦的《夜曲》']

const SCENE_BUTTONS = [
  { id: 'focus', icon: '🧘', label: '专注' },
  { id: 'workout', icon: '🏃', label: '运动' },
  { id: 'sleep', icon: '😴', label: '睡前' },
  { id: 'commute', icon: '🚇', label: '通勤' },
  { id: 'rainy', icon: '🌧️', label: '雨天' },
  { id: 'healing', icon: '💜', label: '疗愈' },
] as const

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
  const sendPresetMessage = useChatStore((state) => state.sendPresetMessage)
  const triggerChatAction = useChatStore((state) => state.triggerAction)
  const conversations = useChatStore((state) => state.conversations)
  const conversationsLoading = useChatStore((state) => state.conversationsLoading)
  const currentConversationId = useChatStore((state) => state.currentConversationId)
  const loadConversations = useChatStore((state) => state.loadConversations)
  const switchConversation = useChatStore((state) => state.switchConversation)
  const startNewConversation = useChatStore((state) => state.startNewConversation)

  const playbackCurrentTrack = usePlaybackStore((state) => state.currentTrack)
  const playbackIsPlaying = usePlaybackStore((state) => state.isPlaying)
  const playbackError = usePlaybackStore((state) => state.error)
  const playbackIsLoading = usePlaybackStore((state) => state.isLoading)
  const loadPlaybackState = usePlaybackStore((state) => state.loadPlaybackState)
  const sendControl = usePlaybackStore((state) => state.sendControl)
  const togglePlayPause = usePlaybackStore((state) => state.togglePlayPause)

  const recommendationError = useRecommendationStore((state) => state.error)
  const recommendationIsLoading = useRecommendationStore((state) => state.isLoading)
  const recommendationHistoryItems = useRecommendationStore((state) => state.historyItems)
  const recommendationHistoryLoading = useRecommendationStore((state) => state.historyLoading)
  const recommendationHistoryError = useRecommendationStore((state) => state.historyError)
  const expandedHistoryId = useRecommendationStore((state) => state.expandedHistoryId)
  const loadRecommendationHistory = useRecommendationStore((state) => state.loadHistory)
  const toggleRecommendationHistoryExpanded = useRecommendationStore((state) => state.toggleExpanded)

  const lyricsLines = useLyricsStore((state) => state.lines)
  const lyricsCurrentLineIndex = useLyricsStore((state) => state.currentLineIndex)
  const lyricsError = useLyricsStore((state) => state.error)
  const lyricsIsLoading = useLyricsStore((state) => state.isLoading)
  const loadCurrentLyrics = useLyricsStore((state) => state.loadCurrentLyrics)

  const playlistItems = usePlaylistStore((state) => state.items)
  const playlistTracksById = usePlaylistStore((state) => state.tracksByPlaylistId)
  const playlistTrackMetaById = usePlaylistStore((state) => state.trackMetaByPlaylistId)
  const selectedPlaylistId = usePlaylistStore((state) => state.selectedPlaylistId)
  const playlistError = usePlaylistStore((state) => state.error)
  const playlistIsLoading = usePlaylistStore((state) => state.isLoading)
  const loadPlaylists = usePlaylistStore((state) => state.loadPlaylists)
  const selectPlaylist = usePlaylistStore((state) => state.selectPlaylist)
  const loadNextPlaylistTracks = usePlaylistStore((state) => state.loadNextPlaylistTracks)
  const loadPreviousPlaylistTracks = usePlaylistStore((state) => state.loadPreviousPlaylistTracks)

  const sceneActivateScene = useSceneStore((state) => state.activateScene)
  const sceneActiveId = useSceneStore((state) => state.activeSceneId)
  const sceneIsLoading = useSceneStore((state) => state.isLoading)

  const personaData = usePersonaStore((state) => state.data)
  const personaIsLoading = usePersonaStore((state) => state.isLoading)
  const personaIsPanelOpen = usePersonaStore((state) => state.isPanelOpen)
  const personaLoad = usePersonaStore((state) => state.loadPersona)
  const personaToggle = usePersonaStore((state) => state.togglePanel)
  const personaUpdateNeg = usePersonaStore((state) => state.updateNegativePreferences)

  const reviewDaily = useReviewStore((state) => state.daily)
  const reviewWeekly = useReviewStore((state) => state.weekly)
  const reviewLoadDaily = useReviewStore((state) => state.loadDaily)
  const reviewLoadWeekly = useReviewStore((state) => state.loadWeekly)

  const [isDictating, setIsDictating] = useState(false)
  const [sidebarTab, setSidebarTab] = useState<'playlists' | 'lyrics' | 'history'>('playlists')
  const [showProfile, setShowProfile] = useState(false)
  const [showPlaylistTracksDrawer, setShowPlaylistTracksDrawer] = useState(false)
  const [trackViewportHeight, setTrackViewportHeight] = useState(420)
  const [trackScrollTop, setTrackScrollTop] = useState(0)
  const [newNegativePref, setNewNegativePref] = useState('')
  const [playlistGenError, setPlaylistGenError] = useState<string | null>(null)

  const trackViewportRef = useRef<HTMLDivElement | null>(null)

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
    if (window.location.search) {
      window.history.replaceState(null, '', window.location.pathname + window.location.hash)
    }
  }, [])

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
    void loadPlaylists()
  }, [authLogin, authSetError, loadCurrentLyrics, loadPlaybackState, loadPlaylists])

  useEffect(() => {
    wsClient.connect()
    const unsubscribe = wsClient.onEvent(applyRealtimeEvent)

    return () => {
      speechDictation.stop()
      unsubscribe()
      wsClient.disconnect()
    }
  }, [speechDictation])

  useEffect(() => {
    if (!showProfile) return
    void loadRecommendationHistory()
  }, [showProfile, loadRecommendationHistory])

  useEffect(() => {
    void personaLoad()
    void reviewLoadDaily()
    void reviewLoadWeekly()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!trackViewportRef.current) return
    const resizeObserver = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (!entry) return
      setTrackViewportHeight(Math.max(200, Math.floor(entry.contentRect.height)))
    })
    resizeObserver.observe(trackViewportRef.current)
    return () => resizeObserver.disconnect()
  }, [showPlaylistTracksDrawer])

  const handleSpotifyConnect = async () => {
    try {
      const result = await apiClient.loginSpotify()
      window.location.href = result.authorizeUrl
    } catch (error) {
      authSetError(error instanceof Error ? error.message : 'Failed to start Spotify login')
    }
  }

  const selectedPlaylist = useMemo(
    () => playlistItems.find((item) => item.id === selectedPlaylistId) ?? null,
    [playlistItems, selectedPlaylistId],
  )
  const selectedTracks = selectedPlaylistId ? (playlistTracksById[selectedPlaylistId] ?? []) : []
  const selectedTrackMeta = selectedPlaylistId ? playlistTrackMetaById[selectedPlaylistId] : undefined

  const totalTrackRows = selectedTracks.length
  const firstVisibleIndex = Math.max(0, Math.floor(trackScrollTop / TRACK_ROW_HEIGHT) - TRACK_OVERSCAN)
  const visibleCount = Math.ceil(trackViewportHeight / TRACK_ROW_HEIGHT) + TRACK_OVERSCAN * 2
  const lastVisibleIndex = Math.min(totalTrackRows, firstVisibleIndex + visibleCount)
  const visibleTracks = selectedTracks.slice(firstVisibleIndex, lastVisibleIndex)
  const virtualTop = firstVisibleIndex * TRACK_ROW_HEIGHT
  const virtualHeight = Math.max(1, totalTrackRows * TRACK_ROW_HEIGHT)

  const onTrackScroll = (event: UIEvent<HTMLDivElement>) => {
    const target = event.currentTarget
    setTrackScrollTop(target.scrollTop)

    const nearBottom = target.scrollHeight - (target.scrollTop + target.clientHeight) < TRACK_ROW_HEIGHT * 4
    const nearTop = target.scrollTop < TRACK_ROW_HEIGHT * 2

    if (selectedPlaylistId && nearBottom) {
      void loadNextPlaylistTracks(selectedPlaylistId)
    }
    if (selectedPlaylistId && nearTop) {
      void loadPreviousPlaylistTracks(selectedPlaylistId)
    }
  }

  const getCoverForIndex = (index: number) => GENERATED_COVERS[index % GENERATED_COVERS.length]
  const getTrackCover = (fallbackIndex: number, imageUrl?: string | null) => imageUrl || getCoverForIndex(fallbackIndex)

  return (
    <div className="app-shell">
      <header className="top-bar panel">
        <div className="brand-stack">
          <p className="eyebrow">AgentMusic</p>
          <h1>Realtime Music Agent</h1>
        </div>
        <div className="top-actions">
          <button type="button" className="secondary" onClick={() => setShowProfile((current) => !current)}>
            Account
          </button>
          <button type="button" onClick={() => void handleSpotifyConnect()}>
            {authStatus === 'authenticated' ? 'Reconnect' : 'Connect Spotify'}
          </button>
        </div>
        {showProfile ? (
          <div className="profile-menu">
            <p>Status: <strong>{authStatus}</strong></p>
            <p>User: {authUserId ?? 'not connected'}</p>
            <div className="account-history">
              <p className="account-history-title">Recommendation History</p>
              {recommendationHistoryLoading ? <p className="muted">Loading history...</p> : null}
              {!recommendationHistoryLoading && recommendationHistoryError ? (
                <p className="muted">{recommendationHistoryError}</p>
              ) : null}
              {!recommendationHistoryLoading && !recommendationHistoryError && recommendationHistoryItems.length === 0 ? (
                <p className="muted">No recommendation history yet.</p>
              ) : null}
              {!recommendationHistoryLoading && !recommendationHistoryError && recommendationHistoryItems.length > 0 ? (
                <div className="account-history-list">
                  {recommendationHistoryItems.map((historyItem) => {
                    const isExpanded = expandedHistoryId === historyItem.id
                    return (
                      <div key={historyItem.id} className="account-history-item">
                        <button
                          type="button"
                          className="account-history-button"
                          onClick={() => toggleRecommendationHistoryExpanded(historyItem.id)}
                        >
                          <strong>{historyItem.title}</strong>
                          <span>{new Date(historyItem.createdAt).toLocaleString()}</span>
                        </button>
                        {isExpanded ? (
                          <div className="account-history-tracks">
                            {historyItem.tracks.map((track) => (
                              <p key={`${historyItem.id}-${track.id}`}>
                                <strong>{track.title}</strong>
                                <span>{track.artist}</span>
                              </p>
                            ))}
                          </div>
                        ) : null}
                      </div>
                    )
                  })}
                </div>
              ) : null}
            </div>
          </div>
        ) : null}
      </header>

      <main className="workspace-grid">
        <aside className="panel sidebar-panel">
          <div className="tab-row">
            <button type="button" className={sidebarTab === 'playlists' ? 'tab active' : 'tab'} onClick={() => setSidebarTab('playlists')}>Playlists</button>
            <button type="button" className={sidebarTab === 'lyrics' ? 'tab active' : 'tab'} onClick={() => setSidebarTab('lyrics')}>Lyrics</button>
            <button type="button" className={sidebarTab === 'history' ? 'tab active' : 'tab'} onClick={() => { setSidebarTab('history'); void loadConversations() }}>History</button>
          </div>

          {sidebarTab === 'playlists' ? (
            <section className="tab-panel playlist-tab-panel">
              <h2>Playlists</h2>
              <div className="playlist-list">
                {playlistItems.length === 0 ? <p className="muted">No playlists yet.</p> : null}
                {playlistItems.map((playlist) => (
                  <button
                    type="button"
                    key={playlist.id}
                    className={`playlist-item ${selectedPlaylistId === playlist.id ? 'active' : ''}`}
                    onClick={() => {
                      selectPlaylist(playlist.id)
                      setShowPlaylistTracksDrawer(true)
                    }}
                  >
                    <img src={getCoverForIndex(playlistItems.findIndex((item) => item.id === playlist.id))} alt="" />
                    <strong>{playlist.name}</strong>
                    <span>{playlist.tracksTotal ?? 0} tracks</span>
                  </button>
                ))}
              </div>

              <div className={`playlist-drawer ${showPlaylistTracksDrawer ? 'open' : ''}`}>
                <div className="playlist-drawer-header">
                  <p className="muted">{selectedPlaylist ? selectedPlaylist.name : 'Select a playlist'}</p>
                  <button type="button" className="secondary" onClick={() => setShowPlaylistTracksDrawer(false)}>Back</button>
                </div>
                <div ref={trackViewportRef} className="virtual-track-viewport" onScroll={onTrackScroll}>
                  <div style={{ height: `${virtualHeight}px`, position: 'relative' }}>
                    <div style={{ transform: `translateY(${virtualTop}px)` }}>
                      {visibleTracks.map((track, visibleIndex) => (
                        <button
                          key={`${selectedPlaylistId}-${track.uri}`}
                          type="button"
                          className="track-item"
                          onClick={() =>
                            void sendControl('play', {
                              contextUri: selectedPlaylist?.uri,
                              offsetUri: track.uri,
                            })
                          }
                        >
                          <img src={getTrackCover(firstVisibleIndex + visibleIndex, track.imageUrl)} alt="" />
                          <strong>{firstVisibleIndex + visibleIndex + 1}. {track.name}</strong>
                          <span>{track.artists.join(', ')}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
                <p className="muted track-meta">Loaded {selectedTracks.length} / {selectedTrackMeta?.total ?? 0}</p>
              </div>
            </section>
          ) : null}

          {sidebarTab === 'lyrics' ? (
            <section className="tab-panel">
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
          ) : null}

          {sidebarTab === 'history' ? (
            <section className="tab-panel">
              <div className="history-header">
                <h2>对话记录</h2>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => { void startNewConversation() }}
                  style={{ fontSize: 12, padding: '4px 10px' }}
                >
                  + 新对话
                </button>
              </div>
              {conversationsLoading ? <p className="muted">加载中...</p> : null}
              {!conversationsLoading && conversations.length === 0 ? (
                <p className="muted">暂无对话记录。</p>
              ) : null}
              {!conversationsLoading && conversations.length > 0 ? (
                <div className="history-list">
                  {conversations.map((conv) => (
                    <button
                      key={conv.id}
                      type="button"
                      className={`history-item${currentConversationId === conv.id ? ' active' : ''}`}
                      onClick={() => { void switchConversation(conv.id); setSidebarTab('playlists') }}
                    >
                      <div className="history-item-content">
                        <span className="history-item-title">{conv.title}</span>
                        <span className="history-item-meta">{conv.messageCount} 条消息</span>
                      </div>
                    </button>
                  ))}
                </div>
              ) : null}
            </section>
          ) : null}

          {/* Music Persona Panel */}
          <div className="persona-panel">
            <h3 onClick={personaToggle}>
              🎭 我的音乐人格 {personaIsPanelOpen ? '▼' : '▶'}
            </h3>
            {personaIsPanelOpen && personaData && (
              <>
                <div className="persona-section">
                  <div className="persona-section-title">语种偏好</div>
                  <div className="persona-tag-cloud">
                    {Object.entries(personaData.language_breakdown).map(([lang, pct]) => (
                      <span key={lang} className="persona-tag">
                        {lang === 'chinese' ? '🇨🇳' : lang === 'english' ? '🇬🇧' : '🌍'} {lang} {Math.round(pct * 100)}%
                      </span>
                    ))}
                  </div>
                </div>

                <div className="persona-section">
                  <div className="persona-section-title">能量偏好</div>
                  <div>
                    <span style={{ fontSize: 12 }}>轻柔</span>
                    <div className="persona-energy-bar">
                      <div className="fill" style={{ width: `${personaData.energy_profile.gentle}%` }} />
                    </div>
                  </div>
                  <div>
                    <span style={{ fontSize: 12 }}>律动</span>
                    <div className="persona-energy-bar">
                      <div className="fill" style={{ width: `${personaData.energy_profile.rhythmic}%` }} />
                    </div>
                  </div>
                  <div>
                    <span style={{ fontSize: 12 }}>激昂</span>
                    <div className="persona-energy-bar">
                      <div className="fill" style={{ width: `${personaData.energy_profile.intense}%` }} />
                    </div>
                  </div>
                </div>

                {personaData.negative_preferences.length > 0 && (
                  <div className="persona-section">
                    <div className="persona-section-title">⛔ 不喜欢</div>
                    {personaData.negative_preferences.map((item, i) => (
                      <div key={i} className="persona-negative-item">
                        <span>{item}</span>
                        <button onClick={async () => {
                          const updated = personaData.negative_preferences.filter((_, idx) => idx !== i)
                          await personaUpdateNeg(updated)
                        }}>✕</button>
                      </div>
                    ))}
                  </div>
                )}
                <div className="persona-section">
                  <div className="persona-add-negative" style={{ display: 'flex', gap: 6 }}>
                    <input
                      type="text"
                      placeholder="输入不喜欢的类型..."
                      value={newNegativePref}
                      onChange={(e) => setNewNegativePref(e.target.value)}
                      style={{ flex: 1, fontSize: 12, padding: '4px 8px', borderRadius: 6, border: '1px solid #3a3a3a', background: '#1a1a1a', color: '#eaeaea' }}
                    />
                    <button
                      style={{ padding: '4px 10px', fontSize: 12, background: '#7c5cfc', border: 'none', borderRadius: 6, color: '#fff', cursor: 'pointer' }}
                      disabled={!newNegativePref.trim()}
                      onClick={async () => {
                        const updated = [...(personaData?.negative_preferences ?? []), newNegativePref.trim()]
                        await personaUpdateNeg(updated)
                        setNewNegativePref('')
                      }}
                    >
                      添加
                    </button>
                  </div>
                </div>

                {personaData.mood_timeline_7d.length > 0 && (
                  <div className="persona-section">
                    <div className="persona-section-title">近 7 天情绪</div>
                    <div className="persona-mood-chart">
                      {personaData.mood_timeline_7d.map((day) => (
                        <div
                          key={day.date}
                          className="persona-mood-bar"
                          style={{ height: `${Math.max(4, day.energy_avg * 10)}px` }}
                          title={`${day.date}: ${day.primary_mood} (${day.energy_avg})`}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
            {personaIsPanelOpen && personaIsLoading && (
              <div className="status loading">加载中...</div>
            )}
          </div>

          {reviewWeekly && (
            <div className="weekly-review-card">
              <h4>📊 本周回顾</h4>
              <div style={{ fontSize: 12, color: '#888', marginBottom: 8 }}>
                {reviewWeekly.week_start} ~ {reviewWeekly.week_end}
              </div>
              {reviewWeekly.top_tracks.length > 0 && (
                <div style={{ marginBottom: 8 }}>
                  <div className="persona-section-title">本周最爱</div>
                  {reviewWeekly.top_tracks.map((track, i) => (
                    <div key={i} style={{ fontSize: 13, padding: '2px 0' }}>
                      {i + 1}. {track.name}
                      <span className="muted"> — {track.artist}</span>
                    </div>
                  ))}
                </div>
              )}
              <div className="summary">💬 {reviewWeekly.ai_summary}</div>
            </div>
          )}
        </aside>

        <section className="panel chat-panel" style={{ '--chat-bg-image': `url(${chatBgDeepPurple})` } as CSSProperties}>
          <h2>Agents Chat</h2>
          <div className="scene-bar">
            {SCENE_BUTTONS.map((btn) => (
              <button
                key={btn.id}
                className={`scene-btn${sceneActiveId === btn.id ? ' active' : ''}`}
                disabled={sceneIsLoading}
                onClick={() => void sceneActivateScene(btn.id)}
              >
                <span className="icon">{btn.icon}</span>
                {btn.label}
              </button>
            ))}
          </div>
          {reviewDaily && (
            <div className="daily-review-banner">
              <span className="mood-icon">
                {reviewDaily.primary_mood === 'focused' ? '🎯' : reviewDaily.primary_mood === 'relaxed' ? '😌' : '🎵'}
              </span>
              <div className="info">
                <strong>今日心情 · {reviewDaily.primary_mood}</strong>
                <span>已记录 {reviewDaily.mood_timeline.length} 个情绪时刻</span>
              </div>
            </div>
          )}
          <div className="chat-log">
            {chatMessages.length === 0 ? <p className="muted">No messages yet.</p> : null}
            {chatMessages.map((message) => (
              <div key={message.id} className={`chat-line ${message.role}`}>
                <span className="chat-role">{message.role}</span>
                <div className={`chat-bubble${message.type === 'error' ? ' chat-bubble-error' : ''}`}>
                  {message.role === 'assistant' && chatIsLoading && !message.content ? (
                    <span className="typing-dots" aria-label="Agent is typing">
                      <i />
                      <i />
                      <i />
                    </span>
                  ) : message.type === 'companion' ? (
                    <div>
                      <p>{message.companion.empathy}</p>
                      <p>{message.companion.reason}</p>
                      <div className="chat-presets">
                        {message.companion.actions.map((action, index) => (
                          <button
                            key={`${message.id}-${action.label}-${index}`}
                            type="button"
                            className="preset-pill"
                            onClick={() => void triggerChatAction(index, message.id)}
                          >
                            {action.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : message.type === 'recommendations' ? (
                    <div className="chat-recommendations">
                      <p className="muted">Recommended for you</p>
                      <div className="chat-recommendation-row">
                        {message.recommendations.map((track) => (
                          <button
                            key={track.id}
                            type="button"
                            className="chat-rec-card"
                            onClick={() =>
                              void sendControl('play', {
                                uris: [track.uri ?? `spotify:track:${track.id}`],
                              })
                            }
                            aria-label={`Play ${track.title} by ${track.artist}`}
                          >
                            <strong>{track.title}</strong>
                            <span>{track.artist}</span>
                            <span className="chat-rec-overlay" aria-hidden>
                              ▶
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    message.content
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="chat-input-row">
            <input
              value={chatPendingInput}
              onChange={(event) => setPendingInput(event.target.value)}
              placeholder="Ask for playback control, playlists, or recommendations"
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void sendMessage() } }}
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
          <div className="chat-presets">
            {CHAT_PRESET_PROMPTS.map((prompt) => (
              <button key={prompt} type="button" className="preset-pill" onClick={() => void sendPresetMessage(prompt)}>
                {prompt}
              </button>
            ))}
            <button
              type="button"
              className="preset-pill preset-pill-gen"
              disabled={!chatPendingInput.trim() || chatIsLoading}
              onClick={async () => {
                if (!chatPendingInput.trim()) return
                try {
                  const result = await apiClient.generatePlaylist(chatPendingInput.trim())
                  alert(`✅ 歌单已创建：${result.name}\n${result.external_url}`)
                } catch (error) {
                  setPlaylistGenError(error instanceof Error ? error.message : '生成失败')
                }
              }}
            >
              🎧 生成歌单
            </button>
          </div>
        </section>
      </main>

      <section className="bottom-player panel">
        <div className="bottom-track">
          <img
            className="bottom-cover"
            src={getTrackCover(selectedPlaylist ? playlistItems.findIndex((item) => item.id === selectedPlaylist.id) : 0, playbackCurrentTrack?.imageUrl)}
            alt=""
          />
          <p className="track-name">{playbackCurrentTrack ? playbackCurrentTrack.title : 'Nothing active'}</p>
          <p className="muted">{playbackCurrentTrack ? playbackCurrentTrack.artist : 'Open Spotify and start playback'}</p>
        </div>
        <div className="bottom-controls">
          <div className="controls-row">
            <button type="button" className="secondary icon-button" aria-label="Previous" onClick={() => void sendControl('previous')}>
              <span aria-hidden>◀◀</span>
            </button>
            <button type="button" className="icon-button" aria-label={playbackIsPlaying ? 'Pause' : 'Play'} onClick={() => void togglePlayPause()}>
              <span aria-hidden>{playbackIsPlaying ? '❚❚' : '▶'}</span>
            </button>
            <button type="button" className="secondary icon-button" aria-label="Next" onClick={() => void sendControl('next')}>
              <span aria-hidden>▶▶</span>
            </button>
          </div>
        </div>
      </section>

      {(authError || chatError || playbackError || recommendationError || lyricsError || playlistError || playlistGenError) && (
        <div className="status error">{authError || chatError || playbackError || recommendationError || lyricsError || playlistError || playlistGenError}</div>
      )}

      {(chatIsLoading || playbackIsLoading || recommendationIsLoading || lyricsIsLoading || playlistIsLoading) && (
        <div className="status loading">Syncing...</div>
      )}
    </div>
  )
}

export default App
