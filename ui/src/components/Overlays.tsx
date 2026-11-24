import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Check, Clock3, Download, History, KeyRound, Mic2, Search, Settings2, ShieldCheck, X } from 'lucide-react'
import type { AuditEntry, HotkeyInfo, ModelInfo, Profile, ProviderInfo, ToolsInfo, VisionInfo } from '../types'

/** Un panneau modal se ferme avec Échap et reçoit le focus à l'ouverture.
 *  Le rappel de fermeture est gardé dans une ref : sinon, chaque rendu du
 *  parent recréerait la fonction et volerait le focus d'un champ en cours
 *  de saisie. */
export function useSheet(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  const close = useRef(onClose)
  close.current = onClose
  useEffect(() => {
    if (!open) return
    ref.current?.focus()
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close.current()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open])
  return ref
}

/** Volet de déploiement générique : utilisé pour passer un satellite en
 *  plein écran sans dupliquer la gestion Échap / focus. */
export function FocusSheet({
  open,
  onClose,
  eyebrow,
  title,
  children,
}: {
  open: boolean
  onClose: () => void
  eyebrow: string
  title: string
  children: ReactNode
}) {
  const sheetRef = useSheet(open, onClose)
  if (!open) return null
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label={title} onMouseDown={onClose}>
      <div ref={sheetRef} tabIndex={-1} className="sheet focus-sheet" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">{eyebrow}</span>
            <h2>{title}</h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
        </header>
        {children}
      </div>
    </div>
  )
}

type ModulesProps = {
  open: boolean
  onClose: () => void
  profiles: Profile[]
  notice: string
  onInstall: (profile: Profile) => void
}

export function ModuleSheet({ open, onClose, profiles, notice, onInstall }: ModulesProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  const sheetRef = useSheet(open, onClose)
  if (!open) return null
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Gestionnaire de modules" onMouseDown={onClose}>
      <div ref={sheetRef} tabIndex={-1} className="sheet" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">JARVIS / MODULE CONTROL</span>
            <h2>Gestionnaire de modules</h2>
            <p>Rien n'est installé automatiquement. Chaque ajout est confirmé.</p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
        </header>
        {notice && <div className="notice">{notice}</div>}
        <div className="module-list">
          {profiles.map((profile) => (
            <div className={`module-row ${profile.available ? 'ready' : ''}`} key={profile.key}>
              <span className="module-state">{profile.available ? <Check size={15} /> : '!'}</span>
              <div className="module-info">
                <strong>{profile.label}</strong>
                <span>{profile.description}</span>
                {!profile.available && (
                  <small>Manquant : {[...profile.missing_python, ...profile.missing_commands].join(', ') || 'à vérifier'}</small>
                )}
              </div>
              {profile.available ? (
                <span className="module-ready">PRÊT</span>
              ) : confirming === profile.key ? (
                <div className="confirm-inline">
                  <button className="tiny primary" onClick={() => { setConfirming(null); onInstall(profile) }}>Confirmer</button>
                  <button className="tiny" onClick={() => setConfirming(null)}>Retour</button>
                </div>
              ) : (
                <button className="tiny" onClick={() => setConfirming(profile.key)}>Installer</button>
              )}
            </div>
          ))}
        </div>
        <footer className="sheet-foot"><ShieldCheck size={14} /> L'installation utilise l'interpréteur courant et vérifie les imports après coup.</footer>
      </div>
    </div>
  )
}

type HistoryProps = {
  open: boolean
  onClose: () => void
  entries: AuditEntry[]
}

export function HistorySheet({ open, onClose, entries }: HistoryProps) {
  const sheetRef = useSheet(open, onClose)
  if (!open) return null
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Historique local" onMouseDown={onClose}>
      <div ref={sheetRef} tabIndex={-1} className="sheet" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">JARVIS / AUDIT LOCAL</span>
            <h2><History size={19} /> Historique</h2>
            <p>Propositions, confirmations, annulations et résultats. Aucune clé n'est enregistrée ici.</p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
        </header>
        {entries.length === 0 ? (
          <p className="empty-note">Aucun événement pour le moment.</p>
        ) : (
          <div className="history-list">
            {entries.map((entry, index) => (
              <div className="history-row" key={index}>
                <span className="history-dot" />
                <div>
                  <strong>{entry.event}</strong>
                  <span>{entry.detail || '—'}</span>
                  <small>{entry.at}</small>
                </div>
              </div>
            ))}
          </div>
        )}
        <footer className="sheet-foot"><ShieldCheck size={14} /> Fichier local : audit.jsonl · lecture seule depuis l'interface.</footer>
      </div>
    </div>
  )
}

type ToolsProps = {
  open: boolean
  onClose: () => void
  tools: ToolsInfo | null
  onAction: (name: string, argument: string, extra?: string) => void
}

export function ToolsSheet({ open, onClose, tools, onAction }: ToolsProps) {
  const [note, setNote] = useState('')
  const [task, setTask] = useState('')
  const [reminderText, setReminderText] = useState('')
  const [due, setDue] = useState('')
  const [eventTitle, setEventTitle] = useState('')
  const [start, setStart] = useState('')
  const [folder, setFolder] = useState('')
  const [query, setQuery] = useState('')
  const sheetRef = useSheet(open, onClose)
  if (!open) return null
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Outils locaux" onMouseDown={onClose}>
      <div ref={sheetRef} tabIndex={-1} className="sheet wide" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">JARVIS / OUTILS LOCAUX</span>
            <h2>Votre organisation</h2>
            <p>Tout reste sur cet ordinateur, dans {tools?.data_dir ?? 'votre dossier Jarvis'}.</p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
        </header>
        <div className="tools-grid">
          <section className="tool-block">
            <h3><Check size={15} /> Notes</h3>
            <p>{tools?.notes ?? 0} ligne(s) dans notes.md</p>
            <textarea value={note} onChange={(event) => setNote(event.target.value)} placeholder="Une idée à garder…" rows={2} />
            <button className="tiny primary" disabled={!note.trim()} onClick={() => { onAction('note', note); setNote('') }}>Enregistrer la note</button>
          </section>
          <section className="tool-block">
            <h3><Check size={15} /> Tâches</h3>
            {(tools?.tasks ?? []).slice(-6).map((item) => (
              <div className="tool-row" key={item.id}>
                <span className={item.done ? 'done' : ''}>{item.text}</span>
                {!item.done && <button className="tiny" onClick={() => onAction('task_done', item.id)}>✓</button>}
              </div>
            ))}
            <input value={task} onChange={(event) => setTask(event.target.value)} placeholder="Nouvelle tâche" />
            <button className="tiny primary" disabled={!task.trim()} onClick={() => { onAction('task_add', task); setTask('') }}>Ajouter la tâche</button>
          </section>
          <section className="tool-block">
            <h3><Clock3 size={15} /> Rappels</h3>
            {(tools?.reminders ?? []).slice(-4).map((item) => (
              <div className="tool-row" key={item.id}><span>{item.text}</span><small>{item.due}</small></div>
            ))}
            <input value={reminderText} onChange={(event) => setReminderText(event.target.value)} placeholder="Que faut-il rappeler ?" />
            <input type="datetime-local" value={due} onChange={(event) => setDue(event.target.value)} aria-label="Date du rappel" />
            <button className="tiny primary" disabled={!reminderText.trim() || !due} onClick={() => { onAction('reminder', `${reminderText.trim()}|${due}`); setReminderText(''); setDue('') }}>Ajouter le rappel</button>
          </section>
          <section className="tool-block">
            <h3><Clock3 size={15} /> Agenda local</h3>
            {(tools?.events ?? []).slice(-4).map((item) => (
              <div className="tool-row" key={item.uid}><span>{item.title}</span><small>{item.start}</small></div>
            ))}
            <input value={eventTitle} onChange={(event) => setEventTitle(event.target.value)} placeholder="Titre de l'événement" />
            <input type="datetime-local" value={start} onChange={(event) => setStart(event.target.value)} aria-label="Date de l'événement" />
            <button className="tiny" onClick={() => onAction('export_calendar', '')}>Exporter agenda.ics</button>
            <button className="tiny primary" disabled={!eventTitle.trim() || !start} onClick={() => { onAction('calendar', `${eventTitle.trim()}|${start}`); setEventTitle(''); setStart('') }}>Ajouter l'événement</button>
          </section>
          <section className="tool-block span-two">
            <h3><Search size={15} /> Rechercher dans un dossier</h3>
            <p>Lecture seule, aucun fichier n'est modifié ni envoyé.</p>
            <div className="tool-inline">
              <input value={folder} onChange={(event) => setFolder(event.target.value)} placeholder="C:\\Users\\Moi\\Documents" />
              <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Mot à chercher" />
              <button className="tiny primary" disabled={!folder.trim() || query.trim().length < 2} onClick={() => onAction('search', `${folder.trim()}|${query.trim()}`)}>Chercher</button>
            </div>
          </section>
        </div>
        <footer className="sheet-foot"><ShieldCheck size={14} /> Aucune commande shell. Chaque outil peut être annulé depuis son jeton d'audit.</footer>
      </div>
    </div>
  )
}

type SettingsProps = {
  open: boolean
  onClose: () => void
  provider: ProviderInfo | null
  models: ModelInfo | null
  hotkey: HotkeyInfo | null
  onSave: (provider: string, model: string, online: boolean) => void
  onKey: (provider: string, key: string) => void
  onModel: (model: string) => void
  onPull: (model: string, confirmed: boolean) => void
  onVoice: (path: string) => void
  onVad: (enabled: boolean) => void
  onHotkey: (enabled: boolean) => void
}

export function SettingsSheet({
  open,
  onClose,
  provider,
  models,
  hotkey,
  onSave,
  onKey,
  onModel,
  onPull,
  onVoice,
  onVad,
  onHotkey,
}: SettingsProps) {
  const [name, setName] = useState(provider?.provider ?? 'ollama')
  const [model, setModel] = useState(provider?.model ?? 'qwen2.5:3b')
  const [online, setOnline] = useState(provider?.online ?? false)
  const [key, setKey] = useState('')
  const [installModel, setInstallModel] = useState('')
  const [confirmPull, setConfirmPull] = useState(false)
  const [voice, setVoice] = useState(models?.current_voice ?? '')
  const [vad, setVad] = useState(true)

  useEffect(() => {
    if (provider) {
      setName(provider.provider)
      setModel(provider.model)
      setOnline(provider.online)
    }
    if (models) {
      setVoice(models.current_voice)
      if (!installModel && models.ollama.length) setInstallModel(models.ollama[0])
    }
  }, [open, provider, models])

  const sheetRef = useSheet(open, onClose)
  if (!open) return null
  const providers = provider?.supported ?? ['ollama', 'openrouter', 'anthropic', 'gemini']
  const installed = [...new Set([...models?.ollama ?? [], model])]
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Réglages" onMouseDown={onClose}>
      <div ref={sheetRef} tabIndex={-1} className="sheet narrow" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">JARVIS / RÉGLAGES</span>
            <h2>Fournisseur & modèles</h2>
            <p>Les clés vont dans le coffre système, jamais dans un fichier.</p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
        </header>
        <div className="field">
          <label htmlFor="provider">Fournisseur</label>
          <select id="provider" value={name} onChange={(event) => setName(event.target.value)}>
            {providers.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="model">Modèle utilisé</label>
          <input id="model" value={model} onChange={(event) => setModel(event.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="installed-model">Modèles déjà sur le PC</label>
          <div className="tool-inline">
            <select id="installed-model" value={installed.includes(model) ? model : installed[0]} onChange={(event) => setModel(event.target.value)}>
              {installed.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <button className="tiny" onClick={() => onModel(model)}>Utiliser</button>
          </div>
        </div>
        <div className="field">
          <label htmlFor="download-model"><Download size={14} /> Télécharger un modèle Ollama</label>
          <div className="tool-inline">
            <input id="download-model" value={installModel} onChange={(event) => { setInstallModel(event.target.value); setConfirmPull(false) }} placeholder="qwen2.5:3b" />
            {!confirmPull ? (
              <button className="tiny" disabled={!installModel.trim()} onClick={() => setConfirmPull(true)}>Télécharger</button>
            ) : (
              <button className="tiny primary" onClick={() => { setConfirmPull(false); onPull(installModel.trim(), true) }}>Confirmer</button>
            )}
          </div>
        </div>
        <div className="field">
          <label htmlFor="piper-voice">Voix Piper locale</label>
          <div className="tool-inline">
            <select id="piper-voice" value={voice} onChange={(event) => setVoice(event.target.value)}>
              <option value="">Aucune voix installée</option>
              {models?.voices.map((item) => <option key={item.path} value={item.path}>{item.name}</option>)}
            </select>
            <button className="tiny" disabled={!voice} onClick={() => onVoice(voice)}>Choisir</button>
          </div>
        </div>
        <label className="toggle-row">
          <input type="checkbox" checked={vad} onChange={(event) => { setVad(event.target.checked); onVad(event.target.checked) }} />
          <span><Mic2 size={15} /> Arrêter l'écoute quand je me tais (VAD)</span>
        </label>
        <label className="toggle-row">
          <input type="checkbox" checked={hotkey?.active ?? false} onChange={(event) => onHotkey(event.target.checked)} />
          <span><Settings2 size={15} /> Raccourci Ctrl+Alt+J {hotkey?.available === false && '(module à installer)'}</span>
        </label>
        <label className="toggle-row">
          <input type="checkbox" checked={online} onChange={(event) => setOnline(event.target.checked)} />
          <span><Settings2 size={15} /> Autoriser les appels en ligne</span>
        </label>
        <button className="wide-button primary" onClick={() => onSave(name, model, online)}>Enregistrer la configuration</button>
        <div className="divider" />
        <div className="field">
          <label htmlFor="api-key"><KeyRound size={14} /> Clé API ({name})</label>
          <input id="api-key" type="password" value={key} onChange={(event) => setKey(event.target.value)} placeholder="••••••••••••" autoComplete="off" />
        </div>
        <button className="wide-button" disabled={!key.trim()} onClick={() => { onKey(name, key); setKey('') }}>
          Enregistrer dans le coffre système
        </button>
        <footer className="sheet-foot"><ShieldCheck size={14} /> {provider?.key_configured ? 'Une clé est déjà configurée.' : 'Aucune clé configurée.'} Le mode hors ligne bloque tout appel distant.</footer>
      </div>
    </div>
  )
}

type VisionProps = {
  vision: VisionInfo | null
  open: boolean
  onClose: () => void
  onStop: () => void
  confidence?: number
}

export function VisionPip({ vision, open, onClose, onStop, confidence }: VisionProps) {
  if (!open) return null
  return (
    <aside className="vision-pip" aria-label="Flux OCR local">
      <header>
        <span><i className={vision?.enabled ? 'live' : ''} /> PIP / VISION OCR</span>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Masquer"><X size={14} /></button>
      </header>
      <div className="vision-screen">
        <div className="vision-reticle" aria-hidden="true"><span /><span /><span /><span /></div>
        {vision?.error ? <p className="vision-error">{vision.error}</p> : vision?.text ? <pre>{vision.text}</pre> : <span className="vision-placeholder">Aucune capture. L'écran n'est jamais transmis.</span>}
      </div>
      <footer>
        <span>{vision?.enabled ? 'CAPTURE ACTIVE · LOCAL' : 'INACTIF'}</span>
        <span title="Le moteur OCR local ne fournit pas de score de confiance">CONFIANCE · {confidence === undefined ? '—' : `${Math.round(confidence)}%`}</span>
        {vision?.enabled && <button type="button" className="tiny" onClick={onStop}>Arrêter</button>}
      </footer>
    </aside>
  )
}
