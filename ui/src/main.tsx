import { useEffect, useMemo, useState } from 'react'
import { motion } from 'motion/react'
import { createRoot } from 'react-dom/client'
import './styles.css'

type Api = { [key: string]: (...args: any[]) => Promise<string> }
type Profile = { key: string; label: string; description: string; available: boolean; state: string; missing_python: string[]; missing_commands: string[] }
declare global { interface Window { pywebview?: { api: Api } } }

const demoProfiles: Profile[] = [
  { key: 'core', label: 'Core', description: 'Fonctions essentielles de Jarvis', available: true, state: 'ready', missing_python: [], missing_commands: [] },
  { key: 'desktop', label: 'Desktop', description: 'Fenêtre native et pont local', available: true, state: 'ready', missing_python: [], missing_commands: [] },
  { key: 'audio', label: 'Audio', description: 'Microphone et transcription Whisper', available: false, state: 'missing', missing_python: ['sounddevice', 'soundfile'], missing_commands: [] },
  { key: 'tts', label: 'Voix', description: 'Synthèse vocale Piper', available: false, state: 'missing', missing_python: ['piper'], missing_commands: [] },
  { key: 'vision', label: 'Vision', description: 'OCR local de l’écran (opt-in)', available: false, state: 'missing', missing_python: ['mss', 'PIL'], missing_commands: ['tesseract'] },
  { key: 'monitoring', label: 'Monitoring', description: 'État du PC et réseau local', available: true, state: 'ready', missing_python: [], missing_commands: [] },
  { key: 'local_ai', label: 'IA locale', description: 'Connexion à Ollama', available: false, state: 'missing', missing_python: ['ollama'], missing_commands: ['ollama'] },
  { key: 'online_ai', label: 'IA en ligne', description: 'Fournisseurs API configurables', available: true, state: 'ready', missing_python: [], missing_commands: [] },
  { key: 'automation', label: 'Automatisation', description: 'Souris et clavier contrôlés', available: false, state: 'missing', missing_python: ['pyautogui'], missing_commands: [] },
]

const callApi = async (name: string, ...args: any[]) => {
  const fn = window.pywebview?.api?.[name]
  if (!fn) return null
  return JSON.parse(await fn(...args))
}

function Face({ speaking, listening }: { speaking: boolean; listening: boolean }) {
  const state = speaking ? 'PARLE' : listening ? 'ÉCOUTE' : 'VEILLE'
  return <div className={`face-stage ${speaking ? 'is-speaking' : ''} ${listening ? 'is-listening' : ''}`}>
    <motion.div className="orbit orbit-a" animate={{ rotate: 360 }} transition={{ duration: 18, repeat: Infinity, ease: 'linear' }} />
    <motion.div className="orbit orbit-b" animate={{ rotate: -360 }} transition={{ duration: 26, repeat: Infinity, ease: 'linear' }} />
    <motion.div className="face-shell" animate={{ scale: speaking ? [1, 1.035, 1] : listening ? [1, 1.015, 1] : 1 }} transition={{ duration: speaking ? .75 : 1.8, repeat: speaking || listening ? Infinity : 0 }}>
      <svg viewBox="0 0 240 260" className="face-svg" aria-label="Visage abstrait de Jarvis">
        <defs><linearGradient id="skin" x1="0" x2="1"><stop stopColor="#fbf5ed"/><stop offset=".48" stopColor="#cfc4c0"/><stop offset="1" stopColor="#6b5960"/></linearGradient><filter id="glow"><feGaussianBlur stdDeviation="7"/></filter></defs>
        <ellipse cx="120" cy="132" rx="78" ry="105" fill="#ef253d" opacity=".12" filter="url(#glow)" />
        <path d="M70 62 Q120 24 170 62 L187 127 Q178 213 120 230 Q62 213 53 127Z" fill="url(#skin)" opacity=".92" />
        <path d="M62 89 Q120 52 178 89" fill="none" stroke="#291b25" strokeWidth="15" strokeLinecap="round" />
        <path d="M75 119 Q96 106 111 120 M129 120 Q144 106 165 119" fill="none" stroke="#190f18" strokeWidth="8" strokeLinecap="round" />
        <path d="M87 120 Q98 116 105 121 M135 121 Q142 116 153 120" fill="none" stroke="#ff394b" strokeWidth="3" strokeLinecap="round" />
        <path d="M120 126 L116 163 L128 166" fill="none" stroke="#57434b" strokeWidth="4" strokeLinecap="round" />
        <path d="M89 190 Q120 207 151 190" fill="none" stroke="#2b1822" strokeWidth="6" strokeLinecap="round" />
        <path d="M88 190 Q120 204 152 190" fill="none" stroke="#f22943" strokeWidth={speaking ? 8 : 3} strokeLinecap="round" opacity=".85" />
      </svg>
    </motion.div>
    <div className="face-caption"><span className="status-dot" /> {state} <em>// UMBRA CORE</em></div>
  </div>
}

function App() {
  const [messages, setMessages] = useState([{ role: 'jarvis', text: 'Console prête. Je suis en veille, Rayhane.' }])
  const [input, setInput] = useState('')
  const [speaking, setSpeaking] = useState(false)
  const [listening, setListening] = useState(false)
  const [modulesOpen, setModulesOpen] = useState(false)
  const [profiles, setProfiles] = useState<Profile[]>(demoProfiles)
  const [moduleNotice, setModuleNotice] = useState('')
  const [system, setSystem] = useState({ cpu: 18, memory: 42, disk: 31 })

  useEffect(() => { (async () => { const dash = await callApi('get_dashboard'); if (dash?.system) setSystem(dash.system); const data = await callApi('get_modules'); if (data?.profiles) setProfiles(data.profiles) })() }, [])
  const readyCount = useMemo(() => profiles.filter(p => p.available).length, [profiles])
  const send = async () => { const text = input.trim(); if (!text) return; setMessages(m => [...m, { role: 'user', text }]); setInput(''); setSpeaking(true); const result = await callApi('send_message', text); setMessages(m => [...m, { role: 'jarvis', text: result?.text || 'Mode local prêt. Connecte le pont Python pour continuer.' }]); setTimeout(() => setSpeaking(false), 1800) }
  const listen = async () => { setListening(true); const result = await callApi('listen'); setListening(false); if (result?.ok === false) { setModulesOpen(true); setModuleNotice(result.message); return } if (result?.text) { setInput(result.text); } }
  const install = async (profile: Profile) => { if (!confirm(`Installer le module ${profile.label} maintenant ?`)) return; setModuleNotice(`Installation de ${profile.label} en cours…`); const result = await callApi('install_module', profile.key, true); setModuleNotice(result?.message || 'Installation terminée.'); const fresh = await callApi('get_modules'); if (fresh?.profiles) setProfiles(fresh.profiles) }

  return <main className="app-shell">
    <header className="topbar"><div className="brand"><span className="brand-mark">◈</span><div><b>JARVIS</b><small>PERSONAL INTELLIGENCE / BENIN NODE</small></div></div><div className="top-meta"><span className="live-pill"><i /> LOCAL LINK</span><span>v0.5.0 // UMBRA</span><button className="icon-button" onClick={() => setModulesOpen(true)}>⚙</button></div></header>
    <section className="main-grid">
      <aside className="rail"><div className="rail-label">SYSTEM</div><div className="rail-item active"><span>⌁</span> Console</div><div className="rail-item" onClick={() => setModulesOpen(true)}><span>◫</span> Modules <b>{profiles.length - readyCount}</b></div><div className="rail-item"><span>◌</span> Mémoire</div><div className="rail-item"><span>⌘</span> Missions</div><div className="rail-bottom"><div className="mini-avatar">R</div><small>RAYHANE<br/><span>ADMIN ACCESS</span></small></div></aside>
      <section className="workspace"><div className="workspace-head"><div><span className="eyebrow">PERSONAL AI / ACTIVE SESSION</span><h1>Bonsoir, Rayhane<span>.</span></h1><p>Ton poste de commandement est opérationnel.</p></div><div className="action-count"><strong>024</strong><span>ACTIONS<br/>COMPLÉTÉES</span></div></div>
        <div className="console-grid"><div className="hero-panel"><div className="panel-kicker">IDENTITY MATRIX <span>● SECURE</span></div><Face speaking={speaking} listening={listening} /><div className="hero-footer"><div><span className="muted">PROVIDER</span><strong>LOCAL / HYBRID</strong></div><div><span className="muted">VOICE</span><strong>{speaking ? 'TRANSMISSION' : 'STANDBY'}</strong></div><button className="stop-button" onClick={async () => { setSpeaking(false); await callApi('stop_speaking') }}>STOP SPEECH</button></div></div>
          <div className="right-stack"><div className="telemetry panel"><div className="panel-title">TELEMETRY <span>LOCAL PC</span></div>{[['CPU', system.cpu], ['MEMORY', system.memory], ['DISK', system.disk]].map(([name, val]) => <div className="metric" key={name as string}><div><span>{name}</span><b>{val}%</b></div><div className="bar"><i style={{ width: `${val}%` }} /></div></div>)}<div className="network"><span className="pulse" /> NETWORK <b>ENCRYPTED / LOOPBACK</b></div></div>
          <div className="module-prompt panel"><span className="prompt-icon">◒</span><div><b>{readyCount}/{profiles.length} modules ready</b><p>{profiles.length - readyCount ? 'Certains modules sont absents.' : 'Tous les systèmes sont prêts.'}</p></div><button onClick={() => setModulesOpen(true)}>GÉRER</button></div></div></div>
        <div className="conversation panel"><div className="panel-title">LIVE CONVERSATION <span>FR-FR / TEXT + VOICE</span></div><div className="messages">{messages.slice(-4).map((m, i) => <div className={`message ${m.role}`} key={i}><span className="message-tag">{m.role === 'jarvis' ? 'JARVIS' : 'YOU'}</span>{m.text}</div>)}</div><div className="composer"><button className={`mic ${listening ? 'active' : ''}`} onClick={listen}>◉</button><input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} placeholder="Écris à Jarvis ou active le microphone…" /><button className="send" onClick={send}>SEND <span>↗</span></button></div></div>
      </section>
    </section>
    {modulesOpen && <div className="modal-backdrop" onClick={() => setModulesOpen(false)}><section className="module-modal" onClick={e => e.stopPropagation()}><div className="modal-head"><div><span className="eyebrow">JARVIS / MODULE CONTROL</span><h2>Gestionnaire de modules</h2><p>Rien n’est installé automatiquement. Chaque ajout est explicite.</p></div><button className="close" onClick={() => setModulesOpen(false)}>×</button></div>{moduleNotice && <div className="notice">{moduleNotice}</div>}<div className="module-list">{profiles.map(p => <div className={`module-row ${p.available ? 'ready' : ''}`} key={p.key}><div className="module-state">{p.available ? '✓' : '!'}</div><div className="module-info"><b>{p.label}</b><span>{p.description}</span>{!p.available && <small>Manquant : {[...p.missing_python, ...p.missing_commands].join(', ')}</small>}</div><button disabled={p.available} onClick={() => install(p)}>{p.available ? 'PRÊT' : 'INSTALLER'}</button></div>)}</div></section></div>}
  </main>
}

createRoot(document.getElementById('root')!).render(<App />)
