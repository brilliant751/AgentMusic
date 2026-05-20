import { expect, test } from '@playwright/test'

test.describe('AgentMusic full flow', () => {
  test.beforeEach(async ({ page }) => {
    const playbackState = {
      isPlaying: false,
      progressMs: 5600,
      durationMs: 180000,
      volumePercent: 48,
      repeatMode: 'off',
      shuffle: false,
      currentTrack: {
        id: 'track-1',
        uri: 'spotify:track:1',
        name: 'Midnight Transit',
        artists: ['Neon Harbor'],
      },
    }

    await page.route('**/api/v1/**', async (route) => {
      const req = route.request()
      const url = new URL(req.url())
      const { pathname } = url
      const method = req.method()

      if (pathname === '/api/v1/me' && method === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ auth: { connected: true }, user: { id: 'spotify-user-e2e' } }),
        })
        return
      }

      if (pathname === '/api/v1/auth/login' && method === 'POST') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ authorizeUrl: 'https://accounts.spotify.com/authorize?mock=1', state: 'mock-state' }),
        })
        return
      }

      if (pathname === '/api/v1/playback/state' && method === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ playback: playbackState }),
        })
        return
      }

      if (pathname === '/api/v1/lyrics/current' && method === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            lyrics: {
              provider: 'lrclib',
              isAvailable: true,
              track: { id: 'track-1', title: 'Midnight Transit', artist: 'Neon Harbor' },
              lines: [
                { startMs: 0, endMs: 4000, text: 'City lights in your eyes' },
                { startMs: 4000, endMs: 8000, text: 'Heartbeat on the avenue' },
              ],
            },
          }),
        })
        return
      }

      if (pathname === '/api/v1/agent/command' && method === 'POST') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ requestId: 'req-e2e', conversationId: 'conv-e2e', status: 'accepted' }),
        })
        return
      }

      if (pathname === '/api/v1/playback/control' && method === 'POST') {
        const body = req.postDataJSON() as { action: string; volumePercent?: number }
        if (body.action === 'play') playbackState.isPlaying = true
        if (body.action === 'pause') playbackState.isPlaying = false
        if (body.action === 'set_volume' && typeof body.volumePercent === 'number') {
          playbackState.volumePercent = body.volumePercent
        }

        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ playback: playbackState }),
        })
        return
      }

      if (pathname === '/api/v1/recommendations/generate' && method === 'POST') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            id: 1,
            title: 'Spotify Recs - city pop',
            prompt: 'city pop',
            createdAt: new Date().toISOString(),
            tracks: [
              { id: 'r1', name: 'Ocean Drive', artist: 'Night Shift', uri: 'spotify:track:r1' },
              { id: 'r2', name: 'Parallel City', artist: 'Starlight Unit', uri: 'spotify:track:r2' },
            ],
          }),
        })
        return
      }

      if (pathname === '/api/v1/playlists' && method === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            items: [{ id: 'p1', name: 'Commute Mix', uri: 'spotify:playlist:p1', tracksTotal: 2 }],
            total: 1,
            limit: 20,
            offset: 0,
          }),
        })
        return
      }

      if (pathname === '/api/v1/playlists/p1/tracks' && method === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            items: [
              { id: 't1', uri: 'spotify:track:t1', name: 'Track One', artists: ['Artist One'] },
              { id: 't2', uri: 'spotify:track:t2', name: 'Track Two', artists: ['Artist Two'] },
            ],
            total: 2,
            limit: 100,
            offset: 0,
          }),
        })
        return
      }

      await route.fulfill({
        status: 404,
        contentType: 'application/json',
        body: JSON.stringify({ error: { message: `Unhandled route: ${method} ${pathname}` } }),
      })
    })
  })

  test('first meaningful state + invalid submit + main success flow', async ({ page }) => {
    await page.goto('/')

    await expect(page.getByRole('heading', { name: 'Minimal Control. Real Playback.' })).toBeVisible()
    await expect(page.getByText('User: spotify-user-e2e')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Now Playing' })).toBeVisible()
    await expect(page.getByText('Midnight Transit')).toBeVisible()

    const chatInput = page.getByPlaceholder('Ask for playback control, playlists, or recommendations')
    await page.getByRole('button', { name: 'Send' }).click()
    await expect(page.getByText(/^user$/)).toHaveCount(0)

    await chatInput.fill('下一首')
    await page.getByRole('button', { name: 'Send' }).click()
    await expect(page.getByText('accepted:req-e2e')).toBeVisible()

    await page.getByRole('button', { name: 'Play' }).click()
    await expect(page.getByRole('button', { name: 'Pause' })).toBeVisible()

    await page.getByText('Commute Mix').click()
    await page.getByText('Track One').click()

    await page.getByPlaceholder('Prompt (optional), e.g. late-night city pop').fill('city pop')
    await page.getByRole('button', { name: 'Generate' }).click()
    await expect(page.getByText('Ocean Drive')).toBeVisible()
    await expect(page.getByText('Parallel City')).toBeVisible()
  })

  test('shows recoverable error when recommendation api fails', async ({ page }) => {
    await page.route('**/api/v1/recommendations/generate', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ error: { message: 'Recommendation service unavailable' } }),
      })
    })

    await page.goto('/')
    await page.getByPlaceholder('Prompt (optional), e.g. late-night city pop').fill('sad songs')
    await page.getByRole('button', { name: 'Generate' }).click()

    await expect(page.getByText('Recommendation service unavailable')).toBeVisible()
  })
})
