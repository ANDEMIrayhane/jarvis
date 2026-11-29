import { useEffect, useRef, useState } from 'react'
import {
  Boxes,
  Clock3,
  Command,
  Cpu,
  History,
  MessageSquare,
  Minus,
  ScanEye,
  Settings2,
  ShieldCheck,
  Sparkles,
  Square,
  Wrench,
  X,
} from 'lucide-react'
import { callApi, callConfirmedApi, hasBridge } from './api'
import { Conversation } from './components/Conversation'
import { Globe } from './components/Globe'
import { FocusSheet, HistorySheet, ModuleSheet, OnboardingSheet, SettingsSheet, ToolsSheet, VisionPip } from './components/Overlays'
import {
  ModuleBadges,
  MonitoringPanel,
  ProviderPanel,
  Satellite,
  SecurityPanel,
} from './components/Satellites'
import type {
  ApiResponse,
  AuditEntry,
  BridgeEvent,
  BridgeTask,
  ChatMessage,
  Dashboard,
  HotkeyInfo,
  MissionInfo,
  ModelInfo,
  ModuleInfo,
  ModuleManifest,
  Presence,
  Profile,
  Reply,
  ToolsInfo,
} from './types'

const DETAILS: Record<Presence, { label: string; detail: string }> = {
  idle: { label: 'Le noyau est en veille', detail: 'Je réponds aux commandes texte et je reste local.' },
  listen: { label: 'Je vous écoute', detail: 'La fin de parole est détectée sur cet ordinateur.' },
  think: { label: 'Je réfléchis', detail: 'Traitement en cours, aucun appel distant en mode hors ligne.' },
  speak: { label: 'Je réponds', detail: 'Synthèse locale : parlez pour interrompre la lecture.' },
  error: { label: 'Anomalie locale', detail: 'Consultez les modules pour rétablir la fonction manquante.' },
}

const STATE_LABEL: Record<Presence, string> = {
  idle: 'VEILLE',
  listen: 'ÉCOUTE',
  think: 'RÉFLEXION',
  speak: 'PAROLE',
  error: 'ANOMALIE',
}

const SATELLITES = ['dialogue', 'providers', 'monitoring', 'modules', 'security'] as const

function nowLabel(): string {
  return new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}

export default function App() {
  // pywebview injecte son API après le chargement du module : l'état est
  // resynchronisé quand l'événement `pywebviewready` est émis, pour ne jamais
  // afficher de données d'aperçu comme si elles venaient du pont.
  const [demo, setDemo] = useState(() => !hasBridge())
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [profiles, setProfiles] = useState<Profile[]>([])
  const [manifest, setManifest] = useState<ModuleManifest | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [presence, setPresence] = useState<Presence>('idle')
  const [listening, setListening] = useState(false)
  const [pendingAction, setPendingAction] = useState<string | null>(null)
  const [pendingToken, setPendingToken] = useState<string | null>(null)
  const [mission, setMission] = useState<MissionInfo | null>(null)
  const [history, setHistory] = useState<AuditEntry[]>([])
  const [tools, setTools] = useState<ToolsInfo | null>(null)
  const [models, setModels] = useState<ModelInfo | null>(null)
  const [tasks, setTasks] = useState<BridgeTask[]>([])
  const [hotkey, setHotkey] = useState<HotkeyInfo | null>(null)
  const [modulesOpen, setModulesOpen] = useState(false)
  const [onboardingOpen, setOnboardingOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [visionOpen, setVisionOpen] = useState(true)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [toolsOpen, setToolsOpen] = useState(false)
  const [conversationOpen, setConversationOpen] = useState(false)
  const [closed, setClosed] = useState<Record<string, boolean>>({})
  const [notice, setNotice] = useState('')
  const [toast, setToast] = useState('')
  const messageId = useRef(0)
  const levelRef = useRef(0)
  const onboardingChecked = useRef(false)
  const onboardingTask = useRef<string | null>(null)
  const focusInput = () => document.querySelector<HTMLInputElement>('.composer input')?.focus()

  const addMessage = (role: ChatMessage['role'], text: string, level = 'info', action: string | null = null) => {
    messageId.current += 1
    const id = messageId.current
    setMessages((current) => [...current, { id, role, text, level, pending_action: action, at: nowLabel() }])
    return id
  }

  const load = async (full = false) => {
    const data = await callApi<Dashboard>('get_dashboard')
    if (data?.ok) {
      setDashboard(data)
      setPendingAction(data.pending_action ?? null)
      setMission(data.mission ?? null)
    }
    const modules = await callApi<ModuleInfo>('get_modules')
    if (modules?.profiles) setProfiles(modules.profiles)
    if (modules?.manifest) setManifest(modules.manifest)
    const state = await callApi<{ tasks: BridgeTask[] }>('get_tasks')
    if (state?.tasks) setTasks(state.tasks)
    if (!full) return
    const [audit, localTools, catalog, shortcut] = await Promise.all([
      callApi<{ ok?: boolean; entries: AuditEntry[] }>('get_history'),
      callApi<ToolsInfo>('get_tools'),
      callApi<ModelInfo>('get_models'),
      callApi<HotkeyInfo>('get_hotkey'),
    ])
    if (audit?.ok) setHistory(audit.entries)
    if (localTools?.ok) setTools(localTools)
    if (catalog?.ok) setModels(catalog)
    if (shortcut?.ok) setHotkey(shortcut)
  }

  const show = (result: ApiResponse | null, fallback: string) => {
    setToast(typeof result?.message === 'string' ? result.message : fallback)
  }

  const activeTask =
    tasks.find((task) => task.status === 'running' || task.status === 'cancelling') ?? null
  const moduleTask = activeTask && ['install_module', 'uninstall_module', 'complete_onboarding'].includes(activeTask.kind)
    ? activeTask
    : null

  const send = async (raw: string, echo = true) => {
    const text = raw.trim()
    if (!text) return
    if (echo) {
      addMessage('user', text)
      setInput('')
    }
    if (demo) setPresence('think')
    messageId.current += 1
    const placeholderId = messageId.current
    setMessages((current) => [
      ...current,
      { id: placeholderId, role: 'jarvis', text: '', at: nowLabel(), streaming: true },
    ])
    const reply = await callApi<Reply>('send_message', text)
    if (reply?.text) {
      setMessages((current) =>
        current.map((message) =>
          message.id === placeholderId
            ? {
                ...message,
                text: reply.text,
                level: reply.level,
                pending_action: reply.pending_action,
                mission: reply.mission ?? null,
                streaming: false,
              }
            : message,
        ),
      )
      setPendingAction(reply.pending_action ?? null)
      setPendingToken(reply.confirmation_token ?? null)
      if (reply.mission) setMission(reply.mission)
    } else {
      setMessages((current) => current.filter((message) => message.id !== placeholderId))
    }
    if (demo) setPresence('idle')
    await load(true)
  }

  // La confirmation est un appel dédié avec jeton à usage unique : le texte
  // « oui » envoyé par le pont ne peut jamais exécuter une action système.
  const confirmPending = async () => {
    if (!pendingAction || !pendingToken) {
      setToast('Confirmation indisponible : relance la demande.')
      return
    }
    const action = pendingAction
    const result = await callApi<{ ok?: boolean; text?: string; message?: string }>(
      'confirm_action', action, pendingToken,
    )
    setPendingAction(null)
    setPendingToken(null)
    addMessage(
      'jarvis',
      result?.text ?? result?.message ?? 'Action non confirmée.',
      result?.ok ? 'success' : 'error',
    )
    await load(true)
  }

  const listen = async () => {
    setListening(true)
    setPresence('listen')
    const result = await callApi<{ ok: boolean; text?: string; message?: string }>('listen')
    setListening(false)
    if (result && result.ok === false) {
      setPresence('error')
      setToast(result.message ?? 'Module audio manquant.')
      setModulesOpen(true)
      return
    }
    if (result?.text) {
      setInput(result.text)
      focusInput()
    } else {
      setPresence('idle')
    }
  }

  const install = async (profile: Profile) => {
    const result = await callConfirmedApi<{ message?: string; code?: string }>('install_module', profile.key, profile.key)
    setNotice(result?.message ?? `Installation de ${profile.label} impossible.`)
    setToast(result?.message ?? '')
    await load(true)
  }

  const uninstall = async (profile: Profile) => {
    const result = await callConfirmedApi<{ message?: string; code?: string }>('uninstall_module', profile.key, profile.key)
    setNotice(result?.message ?? `Retrait de ${profile.label} impossible.`)
    setToast(result?.message ?? '')
    await load(true)
  }

  const finishOnboarding = async (keys: string[]) => {
    const target = [...keys].sort().join(',')
    const result = await callConfirmedApi<{ message?: string; code?: string; task_id?: string }>(
      'complete_onboarding', target, keys,
    )
    if (result?.code === 'task_started') {
      // On garde la feuille ouverte : la fermer maintenant ferait croire que
      // l'installation est finie alors qu'elle vient de commencer.
      onboardingTask.current = typeof result.task_id === 'string' ? result.task_id : null
    } else {
      onboardingTask.current = null
      setOnboardingOpen(false)
    }
    if (result?.message) setToast(result.message)
    await load(true)
  }

  const cancelActiveTask = async () => {
    if (!activeTask) return
    const result = await callApi<{ message?: string }>('cancel_task', activeTask.id)
    show(result, 'Annulation demandée.')
    await load(true)
  }

  const toggleVision = async () => {
    const enabled = dashboard?.vision?.enabled
    const result = await callApi<{ error?: string }>(enabled ? 'stop_vision' : 'start_vision')
    if (result?.error) setToast(result.error)
    setVisionOpen(true)
    await load()
  }

  const missionNext = async (_confirmed: boolean) => {
    const result = await callConfirmedApi<{ ok?: boolean; message?: string; mission?: MissionInfo }>('mission_next', '')
    if (result?.message) show(result, result.message)
    if (result?.mission) setMission(result.mission)
    await load(true)
  }

  const missionUndo = async () => {
    const result = await callApi<{ message?: string }>('mission_undo')
    show(result, 'Étape annulée.')
    await load(true)
  }

  const missionCancel = async () => {
    const result = await callApi<{ message?: string }>('mission_cancel')
    show(result, 'Mission annulée.')
    await load(true)
  }

  const toolAction = async (name: string, argument: string, extra = '') => {
    const result = await callApi<{ message?: string }>('tool_action', name, argument, extra)
    show(result, 'Outil local exécuté.')
    await load(true)
  }

  useEffect(() => {
    const syncBridge = () => setDemo(!hasBridge())
    window.addEventListener('pywebviewready', syncBridge)
    syncBridge()
    return () => window.removeEventListener('pywebviewready', syncBridge)
  }, [])

  useEffect(() => {
    void load(true)
    const timer = window.setInterval(async () => {
      const events = await callApi<{ events: BridgeEvent[] }>('get_events')
      for (const event of events?.events ?? []) {
        if ((event.kind === 'audio:level' || event.kind === 'speech:level') && typeof event.level === 'number') {
          levelRef.current = Math.min(1, Math.max(0, event.level * 12))
        }
        if (event.kind === 'presence' && event.value && typeof event.value === 'string') setPresence(event.value as Presence)
        if (event.kind === 'provider:error' && event.message) setToast(event.message)
        if (event.kind === 'assistant:token' && typeof event.text === 'string' && event.text) {
          setMessages((current) =>
            current.map((message, index) =>
              index === current.length - 1 && message.role === 'jarvis' && message.streaming
                ? { ...message, text: message.text + event.text }
                : message,
            ),
          )
        }
        if (event.kind === 'assistant:done') setPresence('idle')
        if (typeof event.task_id === 'string' && event.kind.startsWith('task:')) {
          if (event.kind === 'task:done' || event.kind === 'task:failed' || event.kind === 'task:cancelled') {
            setToast(event.message ?? 'Opération terminée.')
            if (event.task_id === onboardingTask.current) {
              onboardingTask.current = null
              setOnboardingOpen(false)
            }
          }
        }
        if (event.kind === 'mission:update' && event.mission) setMission(event.mission)
        if (event.kind === 'hotkey:pressed') void listen()
        if (event.kind === 'vision:update' && typeof event.enabled === 'boolean') {
          setDashboard((current) =>
            current
              ? {
                  ...current,
                  vision: {
                    enabled: event.enabled as boolean,
                    text: event.text ?? '',
                    error: event.error ?? null,
                    updated_at: event.at ?? null,
                  },
                }
              : current,
          )
        }
      }
      const hasLevel = (events?.events ?? []).some(
        (event) => event.kind === 'audio:level' || event.kind === 'speech:level',
      )
      if (!hasLevel) levelRef.current *= 0.7
      await load()
    }, 900)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), 4500)
    return () => window.clearTimeout(timer)
  }, [toast])

  // Une seule ouverture automatique par session : un refus explicite ne
  // doit pas faire rejaillir l'assistant à chaque rafraîchissement du bus.
  useEffect(() => {
    if (onboardingChecked.current || !manifest) return
    onboardingChecked.current = true
    if (!demo && manifest.onboarding_done === false) {
      setOnboardingOpen(true)
      setModulesOpen(false)
    }
  }, [manifest])

  const clock = (() => {
    const value = dashboard?.clock
    if (!value) return nowLabel()
    const parsed = new Date(value)
    return Number.isNaN(parsed.getTime()) ? nowLabel() : parsed.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
  })()

  const online = dashboard?.provider?.online ?? false
  const detail = DETAILS[presence]
  const allClosed = SATELLITES.every((id) => closed[id])
  const toggleSat = (id: string) => setClosed((current) => ({ ...current, [id]: !current[id] }))
  const toggleOrbit = () => {
    const next = !allClosed
    setClosed(Object.fromEntries(SATELLITES.map((id) => [id, next])))
  }
  const missingModule = (label: string) => {
    setToast(`${label} indisponible · gestionnaire de modules`)
    setModulesOpen(true)
    void load(true)
  }
  const toggleMode = async () => {
    const result = await callApi('set_mode', !online)
    if (result?.ok !== true) {
      setToast(typeof result?.message === 'string' ? result.message : 'Bascule de mode indisponible sur ce pont local.')
      return
    }
    await load(true)
  }
  // Ces boutons parlent à une seule méthode nommée du pont, qui vérifie
  // elle-même l'action. Aucune méthode arbitraire n'est devinée côté JS.
  const windowAction = async (action: 'minimize' | 'maximize' | 'close') => {
    const result = await callApi<{ ok?: boolean; message?: string }>('window_control', action)
    if (result?.ok !== true) {
      setToast(result?.message ?? 'Contrôle de fenêtre indisponible.')
    }
  }

  const renderConversation = (compact: boolean) => (
    <Conversation
      id={compact ? undefined : 'conversation-focus'}
      compact={compact}
      messages={messages}
      input={input}
      onInput={setInput}
      onSend={() => void send(input)}
      onListen={() => void listen()}
      listening={listening}
      presence={presence}
      pendingAction={pendingAction}
      mission={mission}
      onConfirm={() => void confirmPending()}
      onCancel={() => void send('annuler', false)}
      onMissionNext={(confirmed) => void missionNext(confirmed)}
      onMissionUndo={() => void missionUndo()}
      onMissionCancel={() => void missionCancel()}
    />
  )

  return (
    <div className="app-shell">
      <a className="skip-link" href="#conversation">Aller à la conversation</a>

      <header className="topbar">
        <div className="topbar-id">
          <span className="topbar-mark" aria-hidden="true">◈</span>
          <div>
            <strong>JARVIS <span>//</span> SYSTÈME LOCAL</strong>
            <small>v2.4.0 · COTONOU, BÉNIN [UTC+1]</small>
          </div>
        </div>
        <div className="topbar-status">
          <span className={`mode-pill ${online ? 'online' : 'offline'}`}><i />{online ? 'API AUTORISÉE' : 'HORS LIGNE · RÉSEAU LOCAL'}</span>
          <span className="security-pill"><ShieldCheck size={13} /> ISOLÉ</span>
          {demo && <span className="pill demo">APERÇU</span>}
        </div>
        <div className="topbar-right">
          <span className="clock"><Clock3 size={14} /> {clock}</span>
          <button
            type="button"
            className={`icon-button ${visionOpen ? 'engaged' : ''}`}
            onClick={() => setVisionOpen((value) => !value)}
            aria-label={visionOpen ? 'Masquer le flux OCR' : 'Afficher le flux OCR'}
            title="PIP Vision OCR"
          >
            <ScanEye size={17} />
          </button>
          <button type="button" className="icon-button" onClick={() => { setSettingsOpen(true); void load(true) }} aria-label="Réglages" title="Réglages"><Settings2 size={17} /></button>
          {/* En APERÇU, aucun bouton de fenêtre : le navigateur n'a pas de
              fenêtre native à contrôler et les faux boutons seraient trompeurs. */}
          {!demo && (
            <>
              <span className="window-divider" />
              <div className="window-controls" aria-label="Contrôles de fenêtre">
                <button type="button" onClick={() => void windowAction('minimize')} aria-label="Minimiser"><Minus size={14} /></button>
                <button type="button" onClick={() => void windowAction('maximize')} aria-label="Agrandir"><Square size={11} /></button>
                <button type="button" className="close" onClick={() => void windowAction('close')} aria-label="Fermer"><X size={14} /></button>
              </div>
            </>
          )}
        </div>
      </header>

      <main className={`stage ${allClosed ? 'orbit-only' : ''} ${presence === 'speak' ? 'resonance' : ''}`}>
        <svg className="filaments" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <filter id="filament-glow" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="0.45" result="blur" />
              <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
            </filter>
          </defs>
          <path className={`filament ${!closed.dialogue || presence === 'speak' ? 'hot' : ''}`} d="M50 47 C 40 42, 30 30, 17 17" />
          <path className={`filament ${!closed.providers ? 'hot' : ''}`} d="M50 47 C 60 42, 70 30, 83 17" />
          <path className={`filament ${!closed.monitoring ? 'hot' : ''}`} d="M50 47 C 38 47, 28 50, 17 52" />
          <path className={`filament ${!closed.modules || pendingAction || mission?.state === 'running' ? 'hot' : ''}`} d="M50 47 C 62 47, 72 50, 83 52" />
          <path className={`filament ${!closed.security ? 'hot' : ''}`} d="M50 47 C 40 54, 30 70, 17 83" />
          <circle className="filament-node" cx="50" cy="47" r="0.8" />
        </svg>

        <div className="globe-zone">
          <div className={`globe-frame state-${presence}`}>
            <Globe state={presence} levelRef={levelRef} />
            <span className="globe-tick tick-top" aria-hidden="true" />
            <span className="globe-tick tick-bottom" aria-hidden="true" />
            <span className="globe-tick tick-left" aria-hidden="true" />
            <span className="globe-tick tick-right" aria-hidden="true" />
          </div>
          <div className="globe-readout" aria-live="polite">
            <span className={`readout-state state-${presence}`}><i /> {STATE_LABEL[presence]}</span>
            <strong>{detail.label}</strong>
            <p>{detail.detail}</p>
            <div className="quick-actions" aria-label="Actions rapides">
              <button type="button" onClick={() => void send('/time')}>HEURE LOCALE</button>
              <button type="button" onClick={() => void send('/status')}>STATUT</button>
              <button type="button" onClick={() => void send('ouvre la calculatrice')}>CALCULATRICE</button>
            </div>
          </div>
        </div>

        <div className="satellite-layer">
          <Satellite
            id="conversation"
            index={1}
            code="DIALOGUE"
            title="Console de dialogue"
            short="DIALOGUE"
            icon={<MessageSquare size={15} />}
            open={!closed.dialogue}
            onToggle={() => toggleSat('dialogue')}
            onDeploy={() => setConversationOpen(true)}
            tone={presence === 'speak' ? 'alert' : 'normal'}
          >
            {listening && <div className="transcript-live"><span /> TRANSCRIPTION LOCALE · WHISPER</div>}
            {renderConversation(true)}
          </Satellite>

          <Satellite
            id="providers"
            index={2}
            code="FOURNISSEURS"
            title="Fournisseurs IA & modèles"
            short="MODÈLES"
            icon={<Sparkles size={15} />}
            open={!closed.providers}
            onToggle={() => toggleSat('providers')}
          >
            <ProviderPanel
              dashboard={dashboard}
              models={models}
              online={online}
              onToggleMode={() => void toggleMode()}
              onSettings={() => { setSettingsOpen(true); void load(true) }}
            />
          </Satellite>

          <Satellite
            id="monitoring"
            index={3}
            code="MONITORING"
            title="Monitoring système"
            short="SYSTÈME"
            icon={<Cpu size={15} />}
            open={!closed.monitoring}
            onToggle={() => toggleSat('monitoring')}
          >
            <MonitoringPanel dashboard={dashboard} onModules={() => { setToolsOpen(true); void load(true) }} />
          </Satellite>

          <Satellite
            id="modules"
            index={4}
            code="MODULES"
            title="Gestionnaire de modules"
            short="MODULES"
            icon={<Boxes size={15} />}
            open={!closed.modules}
            onToggle={() => toggleSat('modules')}
            tone={profiles.some((profile) => !profile.available) ? 'alert' : 'normal'}
          >
            <ModuleBadges profiles={profiles} onMissing={missingModule} />
            <button type="button" className="sat-button" onClick={() => { setModulesOpen(true); void load(true) }}>
              <Wrench size={13} /> Ouvrir le gestionnaire
            </button>
          </Satellite>

          <Satellite
            id="security"
            index={5}
            code="SÉCURITÉ"
            title="Sécurité & historique"
            short="SÉCURITÉ"
            icon={<ShieldCheck size={15} />}
            open={!closed.security}
            onToggle={() => toggleSat('security')}
          >
            <SecurityPanel
              dashboard={dashboard}
              historyCount={dashboard?.history_count ?? history.length}
              onHistory={() => { setHistoryOpen(true); void load(true) }}
              onSettings={() => { setSettingsOpen(true); void load(true) }}
            />
          </Satellite>
        </div>

        <button type="button" className="orbit-toggle" onClick={toggleOrbit} aria-pressed={allClosed}>
          {allClosed ? <><Command size={14} /> DÉPLOYER LES SATELLITES</> : <><History size={14} /> MODE ORBITE</>}
        </button>

        <VisionPip
          vision={dashboard?.vision ?? null}
          open={visionOpen}
          onClose={() => setVisionOpen(false)}
          onStop={() => void toggleVision()}
        />
      </main>

      <FocusSheet
        open={conversationOpen}
        onClose={() => setConversationOpen(false)}
        eyebrow="JARVIS / SATELLITE 01"
        title="Console de dialogue — volet complet"
      >
        <div className="focus-conversation">{renderConversation(false)}</div>
      </FocusSheet>
      <ModuleSheet
        open={modulesOpen}
        onClose={() => setModulesOpen(false)}
        profiles={profiles}
        manifest={manifest}
        notice={moduleTask ? moduleTask.message : notice}
        task={moduleTask}
        onCancelTask={() => void cancelActiveTask()}
        onInstall={(profile) => void install(profile)}
        onUninstall={(profile) => void uninstall(profile)}
        onReplayOnboarding={() => { setModulesOpen(false); setOnboardingOpen(true) }}
      />
      <OnboardingSheet
        open={onboardingOpen}
        onClose={() => setOnboardingOpen(false)}
        profiles={profiles}
        notice={activeTask?.kind === 'complete_onboarding' ? activeTask.message : ''}
        onFinish={(keys) => void finishOnboarding(keys)}
      />
      <HistorySheet open={historyOpen} onClose={() => setHistoryOpen(false)} entries={history} />
      <ToolsSheet
        open={toolsOpen}
        onClose={() => setToolsOpen(false)}
        tools={tools}
        onAction={(name, argument, extra) => void toolAction(name, argument, extra)}
      />
      <SettingsSheet
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        provider={dashboard?.provider ?? null}
        models={models}
        hotkey={hotkey}
        onSave={async (provider, model, onlineMode) => {
          const result = await callApi('configure_provider', provider, model, onlineMode)
          setToast(result ? 'Configuration enregistrée.' : 'Enregistrement impossible.')
          setSettingsOpen(false)
          await load(true)
        }}
        onKey={async (provider, key) => {
          const result = await callApi<{ message?: string }>('save_api_key', provider, key)
          setToast(result?.message ?? 'Clé enregistrée.')
          await load(true)
        }}
        onModel={async (model) => {
          const result = await callApi<{ message?: string }>('set_model', model)
          show(result, 'Modèle sélectionné.')
          await load(true)
        }}
        onPull={async (model, _confirmed) => {
          const result = await callConfirmedApi<{ message?: string }>('pull_model', model, model)
          show(result, 'Téléchargement demandé.')
          await load(true)
        }}
        onVoice={async (path) => {
          const result = await callApi<{ message?: string }>('set_voice', path)
          show(result, 'Voix sélectionnée.')
          await load(true)
        }}
        onVad={async (enabled) => {
          const result = await callApi<{ message?: string }>('set_vad', enabled)
          show(result, 'Détection de fin de parole mise à jour.')
          await load(true)
        }}
        onHotkey={async (enabled) => {
          const result = await callApi<{ message?: string }>(enabled ? 'start_hotkey' : 'stop_hotkey')
          show(result, 'Raccourci mis à jour.')
          await load(true)
        }}
      />
      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  )
}
