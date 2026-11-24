import { useState } from 'react'
import { Check, KeyRound, Settings2, ShieldCheck, X } from 'lucide-react'
import type { Profile, ProviderInfo, VisionInfo } from '../types'

type ModulesProps = {
  open: boolean
  onClose: () => void
  profiles: Profile[]
  notice: string
  onInstall: (profile: Profile) => void
}

export function ModuleSheet({ open, onClose, profiles, notice, onInstall }: ModulesProps) {
  const [confirming, setConfirming] = useState<string | null>(null)
  if (!open) return null
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Gestionnaire de modules" onMouseDown={onClose}>
      <div className="sheet" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">JARVIS / MODULE CONTROL</span>
            <h2>Gestionnaire de modules</h2>
            <p>Rien n'est installé automatiquement. Chaque ajout est confirmé.</p>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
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

type SettingsProps = {
  open: boolean
  onClose: () => void
  provider: ProviderInfo | null
  onSave: (provider: string, model: string, online: boolean) => void
  onKey: (provider: string, key: string) => void
}

export function SettingsSheet({ open, onClose, provider, onSave, onKey }: SettingsProps) {
  const [name, setName] = useState(provider?.provider ?? 'ollama')
  const [model, setModel] = useState(provider?.model ?? 'qwen2.5:3b')
  const [online, setOnline] = useState(provider?.online ?? false)
  const [key, setKey] = useState('')

  if (!open) return null
  const providers = provider?.supported ?? ['ollama', 'openrouter', 'anthropic', 'gemini']
  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Réglages" onMouseDown={onClose}>
      <div className="sheet narrow" onMouseDown={(event) => event.stopPropagation()}>
        <header className="sheet-head">
          <div>
            <span className="eyebrow">JARVIS / RÉGLAGES</span>
            <h2>Fournisseur & secrets</h2>
            <p>Les clés vont dans le coffre système, jamais dans un fichier.</p>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Fermer"><X size={18} /></button>
        </header>
        <div className="field">
          <label htmlFor="provider">Fournisseur</label>
          <select id="provider" value={name} onChange={(event) => setName(event.target.value)}>
            {providers.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="model">Modèle</label>
          <input id="model" value={model} onChange={(event) => setModel(event.target.value)} />
        </div>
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
}

export function VisionPip({ vision, open, onClose, onStop }: VisionProps) {
  if (!open) return null
  return (
    <aside className="vision-pip" aria-label="Buffer OCR">
      <header>
        <span><i className={vision?.enabled ? 'live' : ''} /> VISION / OCR</span>
        <button className="icon-button" onClick={onClose} aria-label="Masquer"><X size={14} /></button>
      </header>
      <div className="vision-screen">
        {vision?.error ? <p className="vision-error">{vision.error}</p> : vision?.text ? <pre>{vision.text}</pre> : <span className="vision-placeholder">Aucune capture. L'écran n'est jamais transmis.</span>}
      </div>
      <footer>
        <span>{vision?.enabled ? 'CAPTURE ACTIVE · LOCAL' : 'INACTIF'}</span>
        {vision?.enabled && <button className="tiny" onClick={onStop}>Arrêter</button>}
      </footer>
    </aside>
  )
}
