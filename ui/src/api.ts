import type { ApiResponse } from './types'

type PywebviewApi = Record<string, (...args: unknown[]) => Promise<string>>

declare global {
  interface Window {
    pywebview?: { api: PywebviewApi }
  }
}

export const isDemo = typeof window !== 'undefined' && !window.pywebview

const demoState = {
  presence: 'idle' as const,
  online: false,
  vision: { enabled: false, text: '', error: null as string | null, updated_at: null as number | null },
  messages: [] as { text: string; pending_action: string | null }[],
  facts: [] as string[],
  profiles: [
    { key: 'core', label: 'Core', description: 'Fonctions essentielles', available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'desktop', label: 'Desktop', description: 'Fenêtre native et pont local', available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'audio', label: 'Audio', description: 'Microphone et transcription locale', available: false, state: 'missing', missing_python: ['sounddevice', 'faster_whisper'], missing_commands: [] },
    { key: 'tts', label: 'Voix', description: 'Synthèse Piper', available: false, state: 'missing', missing_python: ['piper'], missing_commands: [] },
    { key: 'vision', label: 'Vision', description: 'OCR local opt-in', available: false, state: 'missing', missing_python: ['mss', 'pytesseract'], missing_commands: ['tesseract'] },
    { key: 'monitoring', label: 'Monitoring', description: 'État du PC', available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'local_ai', label: 'IA locale', description: 'Ollama', available: false, state: 'missing', missing_python: ['ollama'], missing_commands: ['ollama'] },
    { key: 'online_ai', label: 'IA en ligne', description: 'Fournisseurs API', available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'automation', label: 'Automatisation', description: 'Souris et clavier contrôlés', available: false, state: 'missing', missing_python: ['pyautogui'], missing_commands: [] },
  ],
}

function demoResponse(name: string, args: unknown[]): ApiResponse {
  switch (name) {
    case 'get_dashboard':
      return {
        ok: true,
        clock: new Date().toISOString(),
        system: { available: true, platform: 'Aperçu', cpu_percent: 18, memory_percent: 42, disk_percent: 31 },
        metrics: { total: 0, successful: 0, failed: 0, last_action: null, last_at: null },
        vision: demoState.vision,
        speech_available: false,
        provider: { provider: 'ollama', model: 'qwen2.5:3b', online: demoState.online, supported: ['ollama', 'openrouter', 'anthropic', 'gemini'], key_configured: false },
        memory: { preferences: {}, facts: demoState.facts },
        pending_action: demoState.messages.at(-1)?.pending_action ?? null,
        presence: demoState.presence,
      }
    case 'get_events':
      return { ok: true, events: [] }
    case 'get_modules':
      return { profiles: demoState.profiles, python: 'aperçu', last_install: null }
    case 'get_actions':
      return { ok: true, actions: { open_calculator: 'Ouvrir la calculatrice', open_notepad: 'Ouvrir le bloc-notes', open_browser: 'Ouvrir le navigateur', lock_workstation: 'Verrouiller Windows', shutdown: 'Éteindre Windows', cancel_shutdown: "Annuler l'arrêt" } }
    case 'get_installed_apps':
      return { ok: true, apps: [] }
    case 'send_message': {
      const text = String(args[0] ?? '').trim()
      const pending = demoState.messages.at(-1)?.pending_action
      let reply = 'Aperçu de l’interface : connecte le pont Python pour dialoguer.'
      let nextPending: string | null = null
      if (pending) {
        reply = /^(oui|confirmer|confirme)$/i.test(text) ? 'Action confirmée (aperçu).' : 'Action annulée.'
      } else if (/calculatrice|bloc-notes|navigateur/i.test(text)) {
        reply = 'Action proposée. Réponds « confirmer » ou « annuler ».'
        nextPending = 'open_calculator'
      }
      demoState.messages.push({ text: reply, pending_action: nextPending })
      return { ok: true, text: reply, level: nextPending ? 'warning' : 'info', kind: 'simple', pending_action: nextPending, metrics: { total: 0, successful: 0, failed: 0, last_action: null, last_at: null } }
    }
    case 'set_mode':
      demoState.online = Boolean(args[0])
      return { ok: true, mode: demoState.online ? 'online' : 'offline' }
    case 'configure_provider':
      return { ok: true }
    case 'save_api_key':
      return { ok: true, message: 'Aperçu : aucune clé n’est réellement enregistrée.' }
    case 'start_vision':
      demoState.vision = { enabled: true, text: '', error: null, updated_at: Date.now() }
      return demoState.vision
    case 'stop_vision':
      demoState.vision = { ...demoState.vision, enabled: false }
      return demoState.vision
    case 'remember_fact':
      return { ok: true }
    case 'verify_module':
      return { ok: true }
    case 'install_module':
      return { ok: false, code: 'demo_only', message: 'Installation désactivée dans l’aperçu.' }
    default:
      return { ok: true }
  }
}

export async function callApi<T extends ApiResponse = ApiResponse>(
  name: string,
  ...args: unknown[]
): Promise<T | null> {
  if (isDemo) return demoResponse(name, args) as T
  const method = window.pywebview?.api?.[name]
  if (!method) return null
  const raw = await method(...args)
  if (typeof raw !== 'string') return null
  try {
    return JSON.parse(raw) as T
  } catch {
    return null
  }
}
