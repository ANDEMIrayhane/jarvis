import { useEffect, useRef, useState } from 'react'
import { Boxes, Clock3, Command, History, MessageSquare, Settings2, ShieldCheck, Sparkles, Terminal, Wrench } from 'lucide-react'
import { callApi, isDemo } from './api'
import { Conversation } from './components/Conversation'
import { HistorySheet, ModuleSheet, SettingsSheet, ToolsSheet, VisionPip } from './components/Overlays'
import { PresenceCore } from './components/Presence'
import { SystemBar } from './components/SystemBar'
import type {
  ApiResponse,
  AuditEntry,
  BridgeEvent,
  ChatMessage,
  Dashboard,
  HotkeyInfo,
  MissionInfo,
  ModelInfo,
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

function nowLabel(): string {
  return new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}

export default function App() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [profiles, setProfiles] = useState<Profile[]>([])
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [presence, setPresence] = useState<Presence>('idle')
  const [listening, setListening] = useState(false)
  const [pendingAction, setPendingAction] = useState<string | null>(null)
  const [mission, setMission] = useState<MissionInfo | null>(null)
  const [history, setHistory] = useState<AuditEntry[]>([])
  const [tools, setTools] = useState<ToolsInfo | null>(null)
  const [models, setModels] = useState<ModelInfo | null>(null)
  const [hotkey, setHotkey] = useState<HotkeyInfo | null>(null)
  const [modulesOpen, setModulesOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [visionOpen, setVisionOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [toolsOpen, setToolsOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [toast, setToast] = useState('')
  const messageId = useRef(0)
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
    const modules = await callApi<{ profiles: Profile[] }>('get_modules')
    if (modules?.profiles) setProfiles(modules.profiles)
    if (!full) return
    const [audit, localTools, catalog, shortcut] = await Promise.all([
      callApi<{ entries: AuditEntry[] }>('get_history'),
      callApi<ToolsInfo>('get_tools'),
      callApi<ModelInfo>('get_models'),
      callApi<HotkeyInfo>('get_hotkey'),
    ])
    if (audit?.entries) setHistory(audit.entries)
    if (localTools) setTools(localTools)
    if (catalog) setModels(catalog)
    if (shortcut) setHotkey(shortcut)
  }

  const show = (result: ApiResponse | null, fallback: string) => {
    setToast(typeof result?.message === 'string' ? result.message : fallback)
  }

  const send = async (raw: string, echo = true) => {
    const text = raw.trim()
    if (!text) return
    if (echo) {
      addMessage('user', text)
      setInput('')
    }
    if (isDemo) setPresence('think')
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
      if (reply.mission) setMission(reply.mission)
    } else {
      setMessages((current) => current.filter((message) => message.id !== placeholderId))
    }
    if (isDemo) setPresence('idle')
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
    const result = await callApi<{ message?: string }>('install_module', profile.key, true)
    setNotice(result?.message ?? `Installation de ${profile.label} terminée.`)
    await load(true)
  }

  const toggleVision = async () => {
    const enabled = dashboard?.vision?.enabled
    const result = await callApi<{ error?: string }>(enabled ? 'stop_vision' : 'start_vision')
    if (result?.error) setToast(result.error)
    setVisionOpen(true)
    await load()
  }

  const missionNext = async (confirmed: boolean) => {
    const result = await callApi<{ ok?: boolean; message?: string; mission?: MissionInfo }>('mission_next', confirmed)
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
    void load(true)
    const timer = window.setInterval(async () => {
      const events = await callApi<{ events: BridgeEvent[] }>('get_events')
      for (const event of events?.events ?? []) {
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
      await load()
    }, 900)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), 4500)
    return () => window.clearTimeout(timer)
  }, [toast])

  const clock = (() => {
    const value = dashboard?.clock
    if (!value) return nowLabel()
    const parsed = new Date(value)
    return Number.isNaN(parsed.getTime()) ? nowLabel() : parsed.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
  })()

  const detail = DETAILS[presence]
  const online = dashboard?.provider?.online ?? false
  const activeNav = modulesOpen
    ? 'modules'
    : settingsOpen
      ? 'securite'
      : historyOpen
        ? 'historique'
        : toolsOpen
          ? 'outils'
          : 'dialogue'
  const navProps = (key: string) => ({
    className: `rail-item${activeNav === key ? ' active' : ''}`,
    'aria-current': activeNav === key ? ('page' as const) : undefined,
  })

  return (
    <div className="app-shell">
      <a className="skip-link" href="#conversation">Aller à la conversation</a>
      <aside className="rail">
        <div className="rail-brand"><span>◈</span></div>
        <nav aria-label="Navigation principale">
          <button {...navProps('dialogue')} title="Conversation" onClick={focusInput}><MessageSquare size={19} /><span>Dialogue</span></button>
          <button {...navProps('outils')} title="Outils locaux" onClick={() => { setToolsOpen(true); void load(true) }}><Wrench size={19} /><span>Outils</span></button>
          <button {...navProps('historique')} title="Historique local" onClick={() => { setHistoryOpen(true); void load(true) }}><History size={19} /><span>Historique</span></button>
          <button className="rail-item" title="État du système" onClick={() => document.querySelector('.system-bar')?.scrollIntoView({ behavior: 'smooth' })}><Terminal size={19} /><span>État</span></button>
          <button {...navProps('modules')} title="Modules" onClick={() => setModulesOpen(true)}><Boxes size={19} /><span>Modules</span></button>
          <button {...navProps('securite')} title="Sécurité et réglages" onClick={() => { setSettingsOpen(true); void load(true) }}><ShieldCheck size={19} /><span>Sécurité</span></button>
        </nav>
        <div className="rail-footer"><span className="avatar">R</span><span className="rail-footer-text"><b>Rayhane</b><small>ADMIN LOCAL</small></span></div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="brand-block">
            <span className="eyebrow">ASSISTANT PERSONNEL · COTONOU</span>
            <h1>JARVIS<span>.</span></h1>
          </div>
          <div className="topbar-right">
            {isDemo && <span className="pill demo">APERÇU</span>}
            <span className={`pill ${online ? 'online' : 'offline'}`}><i /> {online ? 'EN LIGNE' : 'HORS LIGNE'}</span>
            <span className="clock"><Clock3 size={14} /> {clock}</span>
            <button className="icon-button" onClick={() => { setSettingsOpen(true); void load(true) }} aria-label="Réglages"><Settings2 size={18} /></button>
          </div>
        </header>

        <main className="main-grid">
          <section className="hero panel">
            <div className="hero-head">
              <span className="eyebrow">État du noyau</span>
              <span className="hero-index">EN DIRECT</span>
            </div>
            <PresenceCore state={presence} label={detail.label} detail={detail.detail} />
            <div className="hero-footer">
              <div className="hero-stat"><Sparkles size={15} /><span>Fournisseur</span><b>{dashboard?.provider?.provider ?? '—'}</b></div>
              <div className="hero-stat"><Command size={15} /><span>Actions validées</span><b>{dashboard?.metrics?.successful ?? 0}</b></div>
              <div className="hero-stat"><ShieldCheck size={15} /><span>Mémoire</span><b>{dashboard?.memory?.facts?.length ?? 0} faits</b></div>
            </div>
            <span className="quick-label">Actions rapides</span>
            <div className="quick-actions">
              <button type="button" onClick={() => void send('/time')}>Heure locale</button>
              <button type="button" onClick={() => void send('/status')}>Statut</button>
              <button type="button" onClick={() => void send('ouvre la calculatrice')}>Calculatrice</button>
            </div>
          </section>

          <Conversation
            id="conversation"
            messages={messages}
            input={input}
            onInput={setInput}
            onSend={() => void send(input)}
            onListen={() => void listen()}
            listening={listening}
            presence={presence}
            pendingAction={pendingAction}
            mission={mission}
            onConfirm={() => void send('confirmer', false)}
            onCancel={() => void send('annuler', false)}
            onMissionNext={(confirmed) => void missionNext(confirmed)}
            onMissionUndo={() => void missionUndo()}
            onMissionCancel={() => void missionCancel()}
          />
        </main>

        <SystemBar dashboard={dashboard} profiles={profiles} onModules={() => setModulesOpen(true)} onVision={() => void toggleVision()} />
      </div>

      <VisionPip vision={dashboard?.vision ?? null} open={visionOpen} onClose={() => setVisionOpen(false)} onStop={() => void toggleVision()} />
      <ModuleSheet open={modulesOpen} onClose={() => setModulesOpen(false)} profiles={profiles} notice={notice} onInstall={(profile) => void install(profile)} />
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
        onPull={async (model, confirmed) => {
          const result = await callApi<{ message?: string }>('pull_model', model, confirmed)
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
