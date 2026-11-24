import { useEffect, useMemo, useState } from 'react'
import { motion } from 'motion/react'
import { createRoot } from 'react-dom/client'
import './styles.css'

type Api = { [key: string]: (...args: any[]) => Promise<string> }
type Profile = { key: string; label: string; description: string; available: boolean; state: string; missing_python: string[]; missing_commands: string[] }
type Message = { role: 'jarvis' | 'user'; text: string }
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

const callApi = async (name: string, ...args: any[]) => { const fn = window.pywebview?.api?.[name]; if (!fn) return null; return JSON.parse(await fn(...args)) }

const satellites = [
  { id: 'dialogue', label: 'DIALOGUE', title: 'Console de dialogue', icon: '◌', position: 'sat-tl', detail: 'Conversation vocale et transcription locale.' },
  { id: 'providers', label: 'PROVIDERS', title: 'Fournisseurs IA', icon: '✦', position: 'sat-tr', detail: 'Ollama local / APIs en ligne.' },
  { id: 'monitoring', label: 'MONITORING', title: 'État du système', icon: '⌁', position: 'sat-ml', detail: 'CPU, mémoire, disque et réseau local.' },
  { id: 'modules', label: 'MODULES', title: 'Gestionnaire de modules', icon: '◈', position: 'sat-mr', detail: 'Profils installés et confirmations.' },
  { id: 'security', label: 'SECURITY', title: 'Sécurité & historique', icon: '△', position: 'sat-bl', detail: 'Local isolé / actions validées.' },
] as const

function Globe({ state }: { state: 'idle' | 'listen' | 'think' | 'speak' | 'error' }) {
  const diamonds = useMemo(() => Array.from({ length: 76 }, (_, i) => { const angle = i * 137.5 * Math.PI / 180; const ring = 22 + (i % 9) * 9; return { x: 130 + Math.cos(angle) * ring * (1.08 - (i % 4) * .06), y: 130 + Math.sin(angle) * ring * .9, size: 3 + i % 3, delay: (i % 12) * .09 } }), [])
  return <div className={`globe-wrap globe-${state}`}>
    <motion.div className="resonance resonance-one" animate={{ scale: state === 'listen' || state === 'speak' ? [1, 1.28, 1] : 1, opacity: state === 'error' ? [.15, .5, .15] : [.18, .32, .18] }} transition={{ duration: state === 'error' ? .45 : 2.8, repeat: Infinity }} />
    <motion.div className="resonance resonance-two" animate={{ scale: state === 'think' ? [1, 1.45, 1] : 1 }} transition={{ duration: 1.7, repeat: Infinity }} />
    <motion.div className="globe-orbit" animate={{ rotate: 360 }} transition={{ duration: state === 'think' ? 5 : 20, repeat: Infinity, ease: 'linear' }} />
    <motion.svg className="globe-svg" viewBox="0 0 260 260" animate={{ rotateY: state === 'think' ? 360 : 0, scale: state === 'speak' ? [1, 1.035, 1] : 1 }} transition={{ rotateY: { duration: 4, repeat: Infinity, ease: 'linear' }, scale: { duration: .8, repeat: Infinity } }}>
      <defs><radialGradient id="coreGlow"><stop stopColor="#ff5663" stopOpacity=".8" /><stop offset=".45" stopColor="#9b0f18" stopOpacity=".26" /><stop offset="1" stopColor="#15090d" stopOpacity="0" /></radialGradient><filter id="diamondGlow"><feGaussianBlur stdDeviation="1.8" /></filter></defs>
      <circle cx="130" cy="130" r="119" fill="url(#coreGlow)" />
      <ellipse cx="130" cy="130" rx="82" ry="107" fill="none" stroke="#b8323c" strokeOpacity=".24" />
      <ellipse cx="130" cy="130" rx="107" ry="48" fill="none" stroke="#e60026" strokeOpacity=".2" transform="rotate(-28 130 130)" />
      {diamonds.map((d, i) => <motion.rect key={i} x={d.x - d.size / 2} y={d.y - d.size / 2} width={d.size} height={d.size} rx=".8" fill={i % 5 === 0 ? '#ff5361' : '#9b2632'} transform={`rotate(45 ${d.x} ${d.y})`} animate={{ opacity: state === 'listen' ? [.35, .95, .35] : state === 'think' ? [.25, 1, .25] : state === 'error' ? [0, .65, 0] : [.38, .7, .38], scale: state === 'listen' ? [1, 1.7, 1] : 1 }} transition={{ duration: state === 'error' ? .55 : state === 'think' ? 1.2 : 2.7, delay: d.delay, repeat: Infinity }} />)}
      <circle cx="130" cy="130" r="19" fill="#210b11" stroke="#ff394b" strokeWidth="1.5" /><circle cx="130" cy="130" r="8" fill="#ff394b" opacity=".75" filter="url(#diamondGlow)" />
    </motion.svg>
    <div className="globe-state"><span className="status-dot" />{state === 'listen' ? 'ÉCOUTE / WHISPER' : state === 'think' ? 'RÉFLEXION / CORE' : state === 'speak' ? 'TRANSMISSION / PIPER' : state === 'error' ? 'ANOMALIE LOCALE' : 'VEILLE / RESPIRATION'}</div>
    {state === 'speak' && <div className="waveform">{Array.from({ length: 22 }, (_, i) => <i key={i} style={{ animationDelay: `${i * .04}s` }} />)}</div>}
  </div>
}

function Satellite({ item, expanded, onToggle, onAction }: { item: typeof satellites[number]; expanded: boolean; onToggle: () => void; onAction: () => void }) {
  return <motion.button className={`satellite ${item.position} ${expanded ? 'deployed' : ''}`} onClick={onToggle} onMouseEnter={onToggle} onMouseLeave={() => expanded && onToggle()} layout transition={{ type: 'spring', stiffness: 260, damping: 22 }}>
    <span className="sat-node">{item.icon}</span><span className="sat-copy"><small>{item.label}</small><b>{item.title}</b>{expanded && <em>{item.detail}</em>}</span>{expanded && <span className="sat-open" onClick={e => { e.stopPropagation(); onAction() }}>↗</span>}
  </motion.button>
}

function App() {
  const [messages, setMessages] = useState<Message[]>([{ role: 'jarvis', text: 'Console prête. Je suis en veille, Rayhane.' }])
  const [input, setInput] = useState(''); const [speaking, setSpeaking] = useState(false); const [listening, setListening] = useState(false); const [modulesOpen, setModulesOpen] = useState(false); const [profiles, setProfiles] = useState<Profile[]>(demoProfiles); const [moduleNotice, setModuleNotice] = useState(''); const [activeSatellite, setActiveSatellite] = useState<string | null>(null); const [ocrOpen, setOcrOpen] = useState(true); const [system, setSystem] = useState({ cpu: 18, memory: 42, disk: 31 })
  useEffect(() => { (async () => { const dash = await callApi('get_dashboard'); if (dash?.system) setSystem(dash.system); const data = await callApi('get_modules'); if (data?.profiles) setProfiles(data.profiles) })() }, [])
  const readyCount = useMemo(() => profiles.filter(p => p.available).length, [profiles]); const state = moduleNotice && moduleNotice.includes('absent') ? 'error' : listening ? 'listen' : speaking ? 'speak' : input ? 'think' : 'idle'
  const send = async () => { const text = input.trim(); if (!text) return; setMessages(m => [...m, { role: 'user', text }]); setInput(''); setSpeaking(true); const result = await callApi('send_message', text); setMessages(m => [...m, { role: 'jarvis', text: result?.text || 'Mode local prêt. Connecte le pont Python pour continuer.' }]); setTimeout(() => setSpeaking(false), 1800) }
  const listen = async () => { setListening(true); const result = await callApi('listen'); setListening(false); if (result?.ok === false) { setModuleNotice(result.message); setModulesOpen(true); return } if (result?.text) setInput(result.text) }
  const install = async (profile: Profile) => { if (!confirm(`Installer le module ${profile.label} maintenant ?`)) return; setModuleNotice(`Installation de ${profile.label} en cours…`); const result = await callApi('install_module', profile.key, true); setModuleNotice(result?.message || 'Installation terminée.'); const fresh = await callApi('get_modules'); if (fresh?.profiles) setProfiles(fresh.profiles) }

  return <main className="app-shell"><header className="topbar"><div className="brand"><span className="brand-mark">◈</span><div><b>JARVIS</b><small>SYSTÈME LOCAL / BÉNIN — COTONOU [UTC+1]</small></div></div><div className="top-meta"><span className="live-pill"><i /> LOCAL LINK</span><span>HORS LIGNE / LOOPBACK</span><button className="icon-button" onClick={() => setModulesOpen(true)}>⚙</button></div></header>
    <section className="main-grid"><aside className="rail"><div className="rail-label">SYSTEM</div><div className="rail-item active"><span>⌁</span> Console</div><div className="rail-item" onClick={() => setModulesOpen(true)}><span>◫</span> Modules <b>{profiles.length - readyCount}</b></div><div className="rail-item"><span>◌</span> Mémoire</div><div className="rail-item"><span>⌘</span> Missions</div><div className="rail-bottom"><div className="mini-avatar">R</div><small>RAYHANE<br /><span>ADMIN ACCESS</span></small></div></aside>
      <section className="workspace"><div className="workspace-head"><div><span className="eyebrow">PERSONAL AI / ORBITAL COMMAND</span><h1>Bonsoir, Rayhane<span>.</span></h1><p>Le noyau central est stable. Les satellites attendent une commande.</p></div><div className="action-count"><strong>024</strong><span>ACTIONS<br />VALIDÉES</span></div></div>
        <div className="command-stage"><svg className="filaments" viewBox="0 0 1000 560" preserveAspectRatio="none"><path d="M495 270 C360 170 260 90 130 75" /><path d="M505 270 C650 165 760 92 870 75" /><path d="M490 300 C340 310 260 300 110 290" /><path d="M510 300 C660 315 760 310 900 295" /><path d="M475 330 C350 410 270 455 150 470" /></svg>
          {satellites.map(item => <Satellite key={item.id} item={item} expanded={activeSatellite === item.id} onToggle={() => setActiveSatellite(activeSatellite === item.id ? null : item.id)} onAction={() => item.id === 'modules' ? setModulesOpen(true) : item.id === 'dialogue' ? document.querySelector<HTMLInputElement>('.composer input')?.focus() : undefined} />)}
          <div className="globe-panel"><Globe state={state} /></div>
          <div className="orbital-readout"><span>CORE TEMP</span><b>{state === 'think' ? '74.2°' : state === 'listen' ? '61.8°' : '48.6°'}</b><i /><span>LINK 100%</span></div>
          {ocrOpen && <motion.div className="ocr-pip" initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }}><div className="pip-head"><span><i /> VISION / OCR</span><button onClick={() => setOcrOpen(false)}>×</button></div><div className="pip-screen"><span className="target t1" /><span className="target t2" /><small>BUFFER INACTIF</small><b>SCREEN LOCAL // OPT-IN</b></div><div className="pip-foot"><span>CONFIDENCE —</span><button onClick={() => setOcrOpen(false)}>MASQUER</button></div></motion.div>}
        </div>
        {!ocrOpen && <button className="show-ocr" onClick={() => setOcrOpen(true)}>◫ OUVRIR PIP OCR</button>}
        <div className="below-grid"><div className="conversation panel"><div className="panel-title">LIVE CONVERSATION <span>FR-FR / TEXT + VOICE</span></div><div className="messages">{messages.slice(-3).map((m, i) => <div className={`message ${m.role}`} key={i}><span className="message-tag">{m.role === 'jarvis' ? 'JARVIS' : 'YOU'}</span>{m.text}</div>)}</div><div className="composer"><button className={`mic ${listening ? 'active' : ''}`} onClick={listen}>◉</button><input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} placeholder="Écris à Jarvis ou active le microphone…" /><button className="send" onClick={send}>SEND ↗</button></div></div><div className="telemetry panel"><div className="panel-title">TELEMETRY <span>LOCAL PC</span></div>{[['CPU', system.cpu], ['MEMORY', system.memory], ['DISK', system.disk]].map(([name, val]) => <div className="metric" key={name as string}><div><span>{name}</span><b>{val}%</b></div><div className="bar"><i style={{ width: `${val}%` }} /></div></div>)}<div className="network"><span className="pulse" /> NETWORK <b>LOOPBACK</b></div><button className="manage-button" onClick={() => setModulesOpen(true)}>{readyCount}/{profiles.length} MODULES READY — GÉRER</button></div></div>
      </section></section>
    {modulesOpen && <div className="modal-backdrop" onClick={() => setModulesOpen(false)}><section className="module-modal" onClick={e => e.stopPropagation()}><div className="modal-head"><div><span className="eyebrow">JARVIS / MODULE CONTROL</span><h2>Gestionnaire de modules</h2><p>Rien n’est installé automatiquement. Chaque ajout est explicite.</p></div><button className="close" onClick={() => setModulesOpen(false)}>×</button></div>{moduleNotice && <div className="notice">{moduleNotice}</div>}<div className="module-list">{profiles.map(p => <div className={`module-row ${p.available ? 'ready' : ''}`} key={p.key}><div className="module-state">{p.available ? '✓' : '!'}</div><div className="module-info"><b>{p.label}</b><span>{p.description}</span>{!p.available && <small>Manquant : {[...p.missing_python, ...p.missing_commands].join(', ')}</small>}</div><button disabled={p.available} onClick={() => install(p)}>{p.available ? 'PRÊT' : 'INSTALLER'}</button></div>)}</div></section></div>}
  </main>
}
createRoot(document.getElementById('root')!).render(<App />)
