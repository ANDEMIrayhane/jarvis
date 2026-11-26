import { useState } from 'react'
import type { ReactNode } from 'react'
import { Cpu, HardDrive, Network, ShieldCheck } from 'lucide-react'
import type { Dashboard, ModelInfo, Profile } from '../types'

type SatelliteProps = {
  id: string
  index: number
  code: string
  title: string
  short: string
  icon: ReactNode
  open: boolean
  onToggle: () => void
  onDeploy?: () => void
  children: ReactNode
  tone?: 'alert' | 'normal'
}

/** Nodule sur orbite à l'état replié, carte en verre fumé à l'état ouvert.
 *  Le même bouton pilote les deux états : clavier et souris suivent le même
 *  chemin, et l'attribut aria-expanded garde l'état lisible. */
export function Satellite({
  id,
  index,
  code,
  title,
  short,
  icon,
  open,
  onToggle,
  onDeploy,
  children,
  tone = 'normal',
}: SatelliteProps) {
  const [preview, setPreview] = useState(false)
  const expanded = open || preview
  return (
    <section
      id={id}
      tabIndex={-1}
      className={`satellite sat-${id} ${expanded ? 'is-open' : 'is-closed'} ${tone === 'alert' ? 'sat-alert' : ''}`}
      aria-label={`Satellite ${index} : ${title}`}
      onMouseLeave={() => setPreview(false)}
    >
      <button
        type="button"
        className="satellite-nodule"
        aria-expanded={expanded}
        aria-controls={`${id}-body`}
        onMouseEnter={() => { if (!open) setPreview(true) }}
        onClick={onToggle}
        title={open ? `Replier ${title}` : `Déployer ${title}`}
      >
        <span className="nodule-ring" aria-hidden="true" />
        <span className="nodule-index">0{index}</span>
        <span className="nodule-icon">{icon}</span>
        <span className="nodule-label">{short}</span>
      </button>
      <div className="satellite-body" id={`${id}-body`}>
        <header className="satellite-head">
          <span className="satellite-code">SAT · 0{index} / {code}</span>
          <span className="satellite-head-actions">
            {onDeploy && (
              <button type="button" className="sat-mini-button" onClick={onDeploy} title="Déployer en volet complet">
                ⤢
              </button>
            )}
            <button
              type="button"
              className="sat-mini-button"
              onClick={() => { if (preview && !open) setPreview(false); else onToggle() }}
              title="Replier"
              aria-label={`Replier ${title}`}
            >
              −
            </button>
          </span>
        </header>
        <h3 className="satellite-title">{title}</h3>
        {children}
      </div>
    </section>
  )
}

export function MiniMetric({ label, value, unit = '%', detail }: { label: string; value?: number; unit?: string; detail?: string }) {
  const amount = value ?? 0
  return (
    <div className="mini-metric">
      <div className="mini-metric-head">
        <span>{label}</span>
        <strong>{value === undefined ? '—' : `${Math.round(amount)}${unit}`}</strong>
      </div>
      <div
        className="mini-track"
        role="progressbar"
        aria-label={label}
        aria-valuenow={value === undefined ? 0 : Math.round(amount)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <i style={{ width: `${Math.min(100, Math.max(0, amount))}%` }} />
      </div>
      {detail && <small>{detail}</small>}
    </div>
  )
}

function formatBytes(value?: number): string {
  if (value === undefined) return '—'
  if (value >= 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(1)} Mo`
  if (value >= 1024) return `${(value / 1024).toFixed(0)} Ko`
  return `${Math.round(value)} o`
}

export function MonitoringPanel({ dashboard, onModules }: { dashboard: Dashboard | null; onModules: () => void }) {
  const system = dashboard?.system
  return (
    <>
      <div className="mini-grid">
        <MiniMetric label="CPU" value={system?.cpu_percent} />
        <MiniMetric label="RAM" value={system?.memory_percent} />
        <MiniMetric label="DISQUE" value={system?.disk_percent} />
      </div>
      <div className="sat-rows">
        <div className="sat-row"><Network size={13} /><span>Réseau local</span><b>↑ {formatBytes(system?.network_sent)} · ↓ {formatBytes(system?.network_recv)}</b></div>
        <div className="sat-row"><HardDrive size={13} /><span>Plateforme</span><b>{system?.platform ?? '—'}</b></div>
      </div>
      <button type="button" className="sat-button" onClick={onModules}>
        <Cpu size={13} /> Détail des modules système
      </button>
    </>
  )
}

export function ProviderPanel({
  dashboard,
  models,
  online,
  onToggleMode,
  onSettings,
}: {
  dashboard: Dashboard | null
  models: ModelInfo | null
  online: boolean
  onToggleMode: () => void
  onSettings: () => void
}) {
  const provider = dashboard?.provider
  const model = provider?.model ?? models?.current_model ?? '—'
  return (
    <>
      <div className="provider-card">
        <span className="provider-name">{provider?.provider ?? '—'}</span>
        <strong className="provider-model" title={model}>{model}</strong>
        <span className="provider-caption">moteur actif · local par défaut</span>
      </div>
      <div className="sat-rows">
        <div className="sat-row"><span className="status-dot ok" /> Ollama <b>{provider?.provider === 'ollama' ? 'ACTIF' : 'DISPONIBLE'}</b></div>
        <div className="sat-row"><span className="status-dot ok" /> Piper TTS <b>{dashboard?.speech_available ? 'PRÊT' : 'À INSTALLER'}</b></div>
        <div className="sat-row"><span className={`status-dot ${online ? 'warn' : 'ok'}`} /> API distante <b>{online ? 'AUTORISÉE' : 'BLOQUÉE'}</b></div>
      </div>
      <button type="button" className={`sat-switch ${online ? 'on' : ''}`} onClick={onToggleMode} aria-pressed={online}>
        <span className="switch-track"><i /></span>
        {online ? 'API EN LIGNE' : 'HORS LIGNE · LOCAL'}
      </button>
      {(models?.ollama ?? []).length > 0 && (
        <div className="model-chips">
          {models?.ollama.slice(0, 3).map((name) => <span key={name}>{name}</span>)}
        </div>
      )}
      <button type="button" className="sat-button" onClick={onSettings}>Configurer les fournisseurs</button>
    </>
  )
}

/** Badges générés depuis le pont : ajouter un profil dans `PROFILES` suffit
 *  à le faire apparaître ici, sans toucher à cette interface. */
export function ModuleBadges({ profiles, onMissing }: { profiles: Profile[]; onMissing: (label: string) => void }) {
  if (profiles.length === 0) return <p className="empty-note">Lecture des modules…</p>
  return (
    <div className="module-badges">
      {profiles.map((profile) => {
        const ready = profile.available
        const status = ready
          ? profile.required ? 'ESSENTIEL' : 'OK'
          : profile.missing_commands.length > 0 ? 'OUTIL EXTERNE' : 'ABSENT'
        const missing = [...profile.missing_python, ...profile.missing_commands].join(', ')
        return (
          <button
            type="button"
            key={profile.key}
            className={`module-badge ${ready ? 'ready' : 'missing'}`}
            onClick={() => onMissing(profile.label)}
            title={ready ? `${profile.label} : prêt` : `${profile.label} : ${missing || 'à vérifier'}`}
          >
            <span>{profile.label}</span>
            <b>{status}</b>
          </button>
        )
      })}
    </div>
  )
}

export function SecurityPanel({
  dashboard,
  historyCount,
  onHistory,
  onSettings,
}: {
  dashboard: Dashboard | null
  historyCount: number
  onHistory: () => void
  onSettings: () => void
}) {
  const metrics = dashboard?.metrics
  const mission = dashboard?.mission
  const missionLabel = mission?.state === 'running' ? `ÉTAPE ${mission.index + 1}/${mission.steps.length}` : (mission?.state ?? 'AUCUNE').toUpperCase()
  return (
    <>
      <div className="security-level"><ShieldCheck size={15} /><span>ISOLATION LOCALE</span><b>AUCUNE DONNÉE TRANSMISE</b></div>
      <div className="security-counts">
        <div><strong>{metrics?.successful ?? 0}</strong><span>ACTIONS VALIDÉES</span></div>
        <div><strong>{metrics?.failed ?? 0}</strong><span>ÉCHECS</span></div>
        <div><strong>{historyCount}</strong><span>JOURNAL</span></div>
      </div>
      <div className="sat-row mission-line"><span className="status-dot ok" /> Mission <b>{missionLabel}</b></div>
      <div className="sat-button-row">
        <button type="button" className="sat-button" onClick={onHistory}>Historique</button>
        <button type="button" className="sat-button" onClick={onSettings}>Réglages</button>
      </div>
    </>
  )
}
