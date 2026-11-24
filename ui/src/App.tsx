import { useEffect, useRef, useState } from 'react'
import { Boxes, Clock3, Command, MessageSquare, Settings2, ShieldCheck, Sparkles, Terminal } from 'lucide-react'
import { callApi, isDemo } from './api'
import { Conversation } from './components/Conversation'
import { ModuleSheet, SettingsSheet, VisionPip } from './components/Overlays'
import { PresenceCore } from './components/Presence'
import { SystemBar } from './components/SystemBar'
import type { BridgeEvent, ChatMessage, Dashboard, Presence, Profile, Reply } from './types'

const DETAILS: Record<Presence, { label: string; detail: string }> = {
  idle: { label: 'Le noyau est en veille', detail: 'Je réponds aux commandes texte et je reste local.' },
  listen: { label: 'Je vous écoute', detail: 'La transcription se fait sur cet ordinateur.' },
  think: { label: 'Je réfléchis', detail: 'Traitement en cours, aucun appel distant en mode hors ligne.' },
  speak: { label: 'Je réponds', detail: 'Synthèse vocale locale, interrompable à tout moment.' },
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
  const [modulesOpen, setModulesOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [visionOpen, setVisionOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [toast, setToast] = useState('')
  const messageId = useRef(0)
  const focusInput = () => document.querySelector<HTMLInputElement>('.composer input')?.focus()

  const addMessage = (role: ChatMessage['role'], text: string, level = 'info', action: string | null = null) => {
    messageId.current += 1
    setMessages((current) => [...current, { id: messageId.current, role, text, level, pending_action: action, at: nowLabel() }])
  }

  const load = async () => {
    const data = await callApi<Dashboard>('get_dashboard')
    if (data?.ok) {
      setDashboard(data)
      setPendingAction(data.pending_action ?? null)
    }
    const modules = await callApi<{ profiles: Profile[] }>('get_modules')
    if (modules?.profiles) setProfiles(modules.profiles)
  }

  useEffect(() => {
    void load()
    const timer = window.setInterval(async () => {
      const events = await callApi<{ events: BridgeEvent[] }>('get_events')
      for (const event of events?.events ?? []) {
        if (event.kind === 'presence' && event.value) setPresence(event.value)
        if (event.kind === 'provider:error' && event.message) setToast(event.message)
        if (event.kind === 'vision:update' && typeof event.enabled === 'boolean') {
          setDashboard((current) => current ? {
            ...current,
            vision: { enabled: event.enabled!, text: event.text ?? '', error: event.error ?? null, updated_at: event.at ?? null },
          } : current)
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

  const send = async (raw: string, echo = true) => {
    const text = raw.trim()
    if (!text) return
    if (echo) {
      addMessage('user', text)
      setInput('')
    }
    if (isDemo) setPresence('think')
    const reply = await callApi<Reply>('send_message', text)
    if (reply?.text) {
      addMessage('jarvis', reply.text, reply.level, reply.pending_action)
      setPendingAction(reply.pending_action ?? null)
    }
    if (isDemo) window.setTimeout(() => setPresence('idle'), 500)
    await load()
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
    await load()
  }

  const toggleVision = async () => {
    const enabled = dashboard?.vision?.enabled
    const result = await callApi<{ error?: string }>(enabled ? 'stop_vision' : 'start_vision')
    if (result?.error) setToast(result.error)
    setVisionOpen(true)
    await load()
  }

  const clock = (() => {
    const value = dashboard?.clock
    if (!value) return nowLabel()
    const parsed = new Date(value)
    return Number.isNaN(parsed.getTime()) ? nowLabel() : parsed.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
  })()

  const detail = DETAILS[presence]
  const online = dashboard?.provider?.online ?? false

  return (
    <div className="app-shell">
      <aside className="rail">
        <div className="rail-brand"><span>◈</span></div>
        <nav aria-label="Navigation principale">
          <button className="rail-item active" title="Conversation" onClick={focusInput}><MessageSquare size={19} /><span>Dialogue</span></button>
          <button className="rail-item" title="État du système" onClick={() => document.querySelector('.system-bar')?.scrollIntoView({ behavior: 'smooth' })}><Terminal size={19} /><span>État</span></button>
          <button className="rail-item" title="Modules" onClick={() => setModulesOpen(true)}><Boxes size={19} /><span>Modules</span></button>
          <button className="rail-item" title="Sécurité et réglages" onClick={() => setSettingsOpen(true)}><ShieldCheck size={19} /><span>Sécurité</span></button>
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
            <button className="icon-button" onClick={() => setSettingsOpen(true)} aria-label="Réglages"><Settings2 size={18} /></button>
          </div>
        </header>

        <main className="main-grid">
          <section className="hero panel">
            <div className="hero-head">
              <span className="eyebrow">PRESENCE / CORE</span>
              <span className="hero-index">01 — 04</span>
            </div>
            <PresenceCore state={presence} label={detail.label} detail={detail.detail} />
            <div className="hero-footer">
              <div className="hero-stat"><Sparkles size={15} /><span>Fournisseur</span><b>{dashboard?.provider?.provider ?? '—'}</b></div>
              <div className="hero-stat"><Command size={15} /><span>Actions validées</span><b>{dashboard?.metrics?.successful ?? 0}</b></div>
              <div className="hero-stat"><ShieldCheck size={15} /><span>Mémoire</span><b>{dashboard?.memory?.facts?.length ?? 0} faits</b></div>
            </div>
            <div className="quick-actions">
              <button onClick={() => void send('/time')}>Heure locale</button>
              <button onClick={() => void send('/status')}>Statut</button>
              <button onClick={() => void send('ouvre la calculatrice')}>Calculatrice</button>
            </div>
          </section>

          <Conversation
            messages={messages}
            input={input}
            onInput={setInput}
            onSend={() => void send(input)}
            onListen={() => void listen()}
            listening={listening}
            presence={presence}
            pendingAction={pendingAction}
            onConfirm={() => void send('confirmer', false)}
            onCancel={() => void send('annuler', false)}
          />
        </main>

        <SystemBar dashboard={dashboard} profiles={profiles} onModules={() => setModulesOpen(true)} onVision={() => void toggleVision()} />
      </div>

      <VisionPip vision={dashboard?.vision ?? null} open={visionOpen} onClose={() => setVisionOpen(false)} onStop={() => void toggleVision()} />
      <ModuleSheet open={modulesOpen} onClose={() => setModulesOpen(false)} profiles={profiles} notice={notice} onInstall={(profile) => void install(profile)} />
      <SettingsSheet
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        provider={dashboard?.provider ?? null}
        onSave={async (provider, model, onlineMode) => {
          const result = await callApi('configure_provider', provider, model, onlineMode)
          setToast(result ? 'Configuration enregistrée.' : 'Enregistrement impossible.')
          setSettingsOpen(false)
          await load()
        }}
        onKey={async (provider, key) => {
          const result = await callApi<{ message?: string }>('save_api_key', provider, key)
          setToast(result?.message ?? 'Clé enregistrée.')
          await load()
        }}
      />
      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  )
}
