import { describe, expect, it, vi } from 'vitest'
import {
  createSpeechDictationController,
  isSpeechDictationSupported,
  type SpeechRecognitionEventLike,
  type SpeechRecognitionLike,
} from '../utils/speechDictation'

describe('speech dictation', () => {
  it('detects support using SpeechRecognition/webkitSpeechRecognition', () => {
    expect(isSpeechDictationSupported(undefined)).toBe(false)
    expect(isSpeechDictationSupported({})).toBe(false)

    class MockRecognition implements SpeechRecognitionLike {
      continuous = false
      interimResults = false
      lang = 'en-US'
      onresult: ((event: SpeechRecognitionEventLike) => void) | null = null
      onend: (() => void) | null = null
      start = vi.fn()
      stop = vi.fn()
    }

    expect(isSpeechDictationSupported({ SpeechRecognition: MockRecognition })).toBe(true)
    expect(isSpeechDictationSupported({ webkitSpeechRecognition: MockRecognition })).toBe(true)
  })

  it('writes final dictation result through onResult callback', () => {
    const createdInstances: MockRecognition[] = []

    class MockRecognition implements SpeechRecognitionLike {
      continuous = false
      interimResults = false
      lang = 'en-US'
      onresult: ((event: SpeechRecognitionEventLike) => void) | null = null
      onend: (() => void) | null = null
      start = vi.fn()
      stop = vi.fn()

      constructor() {
        createdInstances.push(this)
      }
    }

    let pendingInput = 'hello'
    const controller = createSpeechDictationController(
      { SpeechRecognition: MockRecognition },
      {
        onResult: (text) => {
          pendingInput = `${pendingInput} ${text}`.trim()
        },
      },
    )

    controller.start()

    const event = {
      resultIndex: 0,
      results: {
        length: 2,
        0: { isFinal: false, length: 1, 0: { transcript: 'ignored interim' } },
        1: { isFinal: true, length: 1, 0: { transcript: 'world' } },
      },
    } satisfies SpeechRecognitionEventLike

    const recognition = createdInstances[0]
    recognition?.onresult?.(event)

    expect(recognition?.start).toHaveBeenCalledTimes(1)
    expect(pendingInput).toBe('hello world')
  })

  it('sets listening true when start succeeds', () => {
    const onListeningChange = vi.fn()

    class MockRecognition implements SpeechRecognitionLike {
      continuous = false
      interimResults = false
      lang = 'en-US'
      onresult: ((event: SpeechRecognitionEventLike) => void) | null = null
      onend: (() => void) | null = null
      start = vi.fn()
      stop = vi.fn()
    }

    const controller = createSpeechDictationController(
      { SpeechRecognition: MockRecognition },
      {
        onResult: () => {},
        onListeningChange,
      },
    )

    controller.start()

    expect(onListeningChange).toHaveBeenNthCalledWith(1, true)
  })

  it('rolls back listening false when start throws', () => {
    const onListeningChange = vi.fn()

    class MockRecognition implements SpeechRecognitionLike {
      continuous = false
      interimResults = false
      lang = 'en-US'
      onresult: ((event: SpeechRecognitionEventLike) => void) | null = null
      onend: (() => void) | null = null
      start = vi.fn(() => {
        throw new Error('start failed')
      })
      stop = vi.fn()
    }

    const controller = createSpeechDictationController(
      { SpeechRecognition: MockRecognition },
      {
        onResult: () => {},
        onListeningChange,
      },
    )

    controller.start()

    expect(onListeningChange).toHaveBeenNthCalledWith(1, true)
    expect(onListeningChange).toHaveBeenNthCalledWith(2, false)
  })

  it('sets listening false on onend and stop', () => {
    const onListeningChange = vi.fn()
    const createdInstances: MockRecognition[] = []

    class MockRecognition implements SpeechRecognitionLike {
      continuous = false
      interimResults = false
      lang = 'en-US'
      onresult: ((event: SpeechRecognitionEventLike) => void) | null = null
      onend: (() => void) | null = null
      start = vi.fn()
      stop = vi.fn()

      constructor() {
        createdInstances.push(this)
      }
    }

    const controller = createSpeechDictationController(
      { SpeechRecognition: MockRecognition },
      {
        onResult: () => {},
        onListeningChange,
      },
    )

    controller.start()
    createdInstances[0]?.onend?.()
    controller.stop()

    expect(onListeningChange).toHaveBeenNthCalledWith(1, true)
    expect(onListeningChange).toHaveBeenNthCalledWith(2, false)
    expect(onListeningChange).toHaveBeenNthCalledWith(3, false)
  })
})
