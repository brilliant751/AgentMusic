export interface SpeechRecognitionResultAlternativeLike {
  transcript: string
}

export interface SpeechRecognitionResultLike {
  isFinal: boolean
  length: number
  [index: number]: SpeechRecognitionResultAlternativeLike
}

export interface SpeechRecognitionEventLike {
  resultIndex: number
  results: {
    length: number
    [index: number]: SpeechRecognitionResultLike
  }
}

export interface SpeechRecognitionLike {
  continuous: boolean
  interimResults: boolean
  lang: string
  onresult: ((event: SpeechRecognitionEventLike) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

export type SpeechRecognitionConstructor = new () => SpeechRecognitionLike

interface SpeechDictationOptions {
  onResult: (text: string) => void
  onListeningChange?: (isListening: boolean) => void
  lang?: string
}

export interface SpeechDictationController {
  start: () => void
  stop: () => void
}

export function getSpeechRecognitionConstructor(
  speechWindow: unknown,
): SpeechRecognitionConstructor | null {
  if (!speechWindow || typeof speechWindow !== 'object') {
    return null
  }

  const speechRecognition = (speechWindow as { SpeechRecognition?: SpeechRecognitionConstructor })
    .SpeechRecognition
  const webkitSpeechRecognition = (speechWindow as { webkitSpeechRecognition?: SpeechRecognitionConstructor })
    .webkitSpeechRecognition
  return speechRecognition ?? webkitSpeechRecognition ?? null
}

export function isSpeechDictationSupported(speechWindow: unknown): boolean {
  return getSpeechRecognitionConstructor(speechWindow) !== null
}

export function createSpeechDictationController(
  speechWindow: unknown,
  options: SpeechDictationOptions,
): SpeechDictationController {
  const RecognitionCtor = getSpeechRecognitionConstructor(speechWindow)

  if (!RecognitionCtor) {
    return {
      start: () => {},
      stop: () => {},
    }
  }

  const recognition = new RecognitionCtor()
  recognition.continuous = true
  recognition.interimResults = true
  recognition.lang = options.lang ?? 'zh-CN'

  recognition.onresult = (event) => {
    const nextText: string[] = []

    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const result = event.results[index]
      if (result?.isFinal) {
        nextText.push(result[0]?.transcript ?? '')
      }
    }

    if (nextText.length > 0) {
      options.onResult(nextText.join(' ').trim())
    }
  }

  recognition.onend = () => {
    options.onListeningChange?.(false)
  }

  return {
    start: () => {
      options.onListeningChange?.(true)
      try {
        recognition.start()
      } catch {
        options.onListeningChange?.(false)
      }
    },
    stop: () => {
      recognition.stop()
      options.onListeningChange?.(false)
    },
  }
}
