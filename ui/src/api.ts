import type { ApiResponse, ModuleManifest } from './types'

type PywebviewApi = Record<string, (...args: unknown[]) => Promise<string>>

declare global {
  interface Window {
    pywebview?: { api: PywebviewApi }
  }
}

/** Vrai seulement si le pont est réellement présent *au moment de l'appel*.

pywebview injecte `window.pywebview` et déclenche `pywebviewready` après le
chargement du module : une constante calculée à l'import resterait bloquée sur
l'APERÇU et renverrait des réponses fictives alors que le pont est connecté.
*/
export function hasBridge(): boolean {
  return typeof window !== 'undefined' && Boolean(window.pywebview?.api)
}

const demoState = {
  presence: 'idle' as const,
  online: false,
  vision: { enabled: false, text: '', error: null as string | null, updated_at: null as number | null },
  messages: [] as { text: string; pending_action: string | null }[],
  facts: [] as string[],
  history: [] as { at: string; event: string; detail: string }[],
  mission: { id: null, state: 'idle', steps: [], index: 0, text: '' } as Record<string, unknown>,
  hotkey: false,
  profiles: [
    { key: 'core', label: 'Core', description: 'Fonctions essentielles', required: true, available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'desktop', label: 'Desktop', description: 'Fenêtre native et pont local', required: true, available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'audio', label: 'Audio', description: 'Microphone et transcription locale', available: false, state: 'missing', missing_python: ['sounddevice', 'faster_whisper'], missing_commands: [] },
    { key: 'tts', label: 'Voix', description: 'Synthèse Piper', available: false, state: 'missing', missing_python: ['piper'], missing_commands: [] },
    { key: 'vision', label: 'Vision', description: 'OCR local opt-in', available: false, state: 'missing', missing_python: ['mss', 'pytesseract'], missing_commands: ['tesseract'] },
    { key: 'monitoring', label: 'Monitoring', description: 'État du PC', available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'local_ai', label: 'IA locale', description: 'Ollama', available: false, state: 'missing', missing_python: ['ollama'], missing_commands: ['ollama'] },
    { key: 'online_ai', label: 'IA en ligne', description: 'Fournisseurs API', available: true, state: 'ready', missing_python: [], missing_commands: [] },
    { key: 'automation', label: 'Automatisation', description: 'Souris et clavier contrôlés', available: false, state: 'missing', missing_python: ['pyautogui'], missing_commands: [] },
    { key: 'hotkey', label: 'Raccourci', description: 'Ctrl+Alt+J pour appeler Jarvis', available: false, state: 'missing', missing_python: ['keyboard'], missing_commands: [] },
  ],
  // L'aperçu n'est pas un premier lancement : sinon l'assistant masquerait
  // la console dès l'ouverture. Il reste rejouable depuis le gestionnaire.
  manifest: {
    version: 1,
    onboarding_done: true,
    selected: ['core', 'desktop', 'monitoring', 'online_ai'],
    records: {},
    updated_at: null,
    path: 'aperçu',
  } satisfies ModuleManifest,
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
        mission: demoState.mission,
        tools: { ok: true, data_dir: 'aperçu', notes: 0, tasks: [], reminders: [], events: [], calendar_exported: false },
        history_count: demoState.history.length,
        pending_action: demoState.messages.at(-1)?.pending_action ?? null,
        presence: demoState.presence,
      }
    case 'get_events':
      return { ok: true, events: [] }
    case 'get_tasks':
      return { ok: true, tasks: [] }
    case 'cancel_task':
    case 'wait_task':
      return { ok: false, code: 'demo_only', message: 'Suivi de tâches désactivé dans l’aperçu.' }
    case 'window_control':
      return { ok: false, code: 'demo_only', message: 'Contrôle de fenêtre indisponible dans l’aperçu.' }
    case 'request_confirmation':
      return { ok: true, token: 'aperçu', action: String(args[0] ?? ''), target: String(args[1] ?? '') }
    case 'get_modules':
      return { ok: true, profiles: demoState.profiles, python: 'aperçu', last_install: null, manifest: demoState.manifest }
    case 'get_actions':
      return { ok: true, actions: { open_calculator: 'Ouvrir la calculatrice', open_notepad: 'Ouvrir le bloc-notes', open_browser: 'Ouvrir le navigateur', lock_workstation: 'Verrouiller Windows', shutdown: 'Éteindre Windows', cancel_shutdown: "Annuler l'arrêt" } }
    case 'get_installed_apps':
      return { ok: true, apps: [] }
    case 'send_message': {
      const text = String(args[0] ?? '').trim()
      const pending = demoState.messages.at(-1)?.pending_action
      let reply = 'Aperçu de l’interface : connecte le pont Python pour dialoguer.'
      let nextPending: string | null = null
      let mission = null
      if (pending) {
        const confirmed = /^(oui|confirmer|confirme)$/i.test(text)
        reply = confirmed ? 'Action confirmée (aperçu).' : 'Action annulée.'
        demoState.history.push({ at: new Date().toISOString(), event: confirmed ? 'action_confirmed' : 'action_cancelled', detail: 'Action de démonstration' })
      } else if (/calculatrice|bloc-notes|navigateur/i.test(text)) {
        reply = 'Action proposée. Réponds « confirmer » ou « annuler ».'
        nextPending = 'open_calculator'
        demoState.history.push({ at: new Date().toISOString(), event: 'action_proposed', detail: 'Action proposée (aperçu)' })
      } else if (/organise|prépare|puis/i.test(text)) {
        reply = 'Mission détectée. Confirme chaque étape une par une (aperçu).'
        mission = { id: 'aperçu', state: 'running', text, index: 0, steps: [
          { label: 'Écrire la note', tool: 'note', status: 'pending', args: {} },
          { label: 'Ajouter la tâche', tool: 'task_add', status: 'pending', args: {} },
          { label: 'Vérifier le résultat', tool: null, status: 'pending', args: {} },
        ] }
        demoState.mission = mission
      }
      demoState.messages.push({ text: reply, pending_action: nextPending })
      return { ok: true, text: reply, level: nextPending || mission ? 'warning' : 'info', kind: mission ? 'mission' : 'simple', pending_action: nextPending, confirmation_token: nextPending ? 'aperçu' : null, mission, metrics: { total: 0, successful: 0, failed: 0, last_action: null, last_at: null } }
    }
    case 'confirm_action':
      return { ok: true, text: 'Action confirmée (aperçu).', level: 'success' }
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
    case 'uninstall_module':
      return { ok: false, code: 'demo_only', message: 'Désinstallation désactivée dans l’aperçu.' }
    case 'complete_onboarding':
      return { ok: false, code: 'demo_only', message: 'Assistant de premier lancement : connecte le pont Python pour installer.' }
    case 'get_history':
      return { ok: true, entries: demoState.history, count: demoState.history.length }
    case 'get_models':
      return { ok: true, current_model: 'qwen2.5:3b', current_voice: '', ollama: [], voices: [] }
    case 'get_tools':
      return { ok: true, data_dir: 'aperçu', notes: 0, tasks: [], reminders: [], events: [], calendar_exported: false }
    case 'get_mission':
      return demoState.mission
    case 'mission_next':
    case 'mission_undo':
    case 'mission_cancel':
      return { ok: false, code: 'demo_only', message: 'Missions désactivées dans l’aperçu.' }
    case 'tool_action':
    case 'tool_undo':
      return { ok: false, code: 'demo_only', message: 'Outils désactivés dans l’aperçu.' }
    case 'pull_model':
    case 'set_model':
    case 'set_voice':
    case 'set_vad':
      return { ok: false, code: 'demo_only', message: 'Réglages désactivés dans l’aperçu.' }
    case 'get_hotkey':
      return { ok: true, combo: 'ctrl+alt+j', available: false, active: demoState.hotkey }
    case 'start_hotkey':
      demoState.hotkey = true
      return { ok: true, message: 'Aperçu : raccourci non enregistré.' }
    case 'stop_hotkey':
      demoState.hotkey = false
      return { ok: true }
    default:
      return { ok: true }
  }
}

function bridgeError(message: string): ApiResponse {
  return { ok: false, code: 'bridge_error', message }
}

export async function callApi<T extends ApiResponse = ApiResponse>(
  name: string,
  ...args: unknown[]
): Promise<T | null> {
  if (!hasBridge()) return demoResponse(name, args) as T
  const method = window.pywebview?.api?.[name]
  if (!method) return bridgeError(`Méthode « ${name} » absente du pont local.`) as T
  try {
    const raw = await method(...args)
    if (typeof raw !== 'string') return bridgeError('Réponse du pont local invalide.') as T
    try {
      return JSON.parse(raw) as T
    } catch {
      return bridgeError('Réponse du pont local illisible.') as T
    }
  } catch {
    return bridgeError('Le pont local n’a pas répondu.') as T
  }
}

/** Demande au backend un jeton à usage unique avant une action durable. */
export async function callConfirmedApi<T extends ApiResponse = ApiResponse>(
  name: string,
  target: string,
  ...args: unknown[]
): Promise<T | null> {
  const confirmation = await callApi<{ ok?: boolean; token?: string; message?: string }>(
    'request_confirmation',
    name,
    target,
  )
  if (!confirmation?.ok || typeof confirmation.token !== 'string') {
    return bridgeError(
      confirmation?.message ?? 'Confirmation indisponible : aucune action n’a été effectuée.',
    ) as T
  }
  return callApi<T>(name, ...args, confirmation.token)
}
