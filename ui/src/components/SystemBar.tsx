import { Activity, Boxes, Cpu, HardDrive, MemoryStick, ScanEye, WifiOff } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Dashboard, Profile } from '../types'

type Props = {
  dashboard: Dashboard | null
  profiles: Profile[]
  onModules: () => void
  onVision: () => void
}

function Metric({ icon, label, value }: { icon: ReactNode; label: string; value?: number }) {
  const amount = value ?? 0
  return (
    <div className="metric">
      <div className="metric-top">
        <span className="metric-icon">{icon}</span>
        <span className="metric-label">{label}</span>
        <strong>{value === undefined ? '—' : `${amount}%`}</strong>
      </div>
      <div className="metric-track" role="progressbar" aria-label={label} aria-valuenow={amount} aria-valuemin={0} aria-valuemax={100}>
        <i style={{ width: `${amount}%` }} />
      </div>
    </div>
  )
}

export function SystemBar({ dashboard, profiles, onModules, onVision }: Props) {
  const system = dashboard?.system
  const ready = profiles.filter((profile) => profile.available).length
  const total = profiles.length
  return (
    <section className="system-bar" aria-label="État du système">
      <div className="system-metrics">
        <Metric icon={<Cpu size={15} />} label="CPU" value={system?.cpu_percent} />
        <Metric icon={<MemoryStick size={15} />} label="MÉMOIRE" value={system?.memory_percent} />
        <Metric icon={<HardDrive size={15} />} label="DISQUE" value={system?.disk_percent} />
      </div>
      <div className="system-actions">
        <div className="system-chip">
          <WifiOff size={14} />
          <span>{dashboard?.provider?.online ? 'EN LIGNE' : 'HORS LIGNE'}</span>
        </div>
        <button className="system-chip button" onClick={onModules}>
          <Boxes size={14} />
          <span>{total ? `${ready}/${total}` : '—'} MODULES</span>
        </button>
        <button className={`system-chip button ${dashboard?.vision?.enabled ? 'active' : ''}`} onClick={onVision}>
          <ScanEye size={14} />
          <span>{dashboard?.vision?.enabled ? 'ARRÊTER OCR' : 'VISION OCR'}</span>
        </button>
        <div className="system-chip muted" title={system?.platform}>
          <Activity size={14} />
          <span>{system?.available ? 'LOCAL' : 'INDISPONIBLE'}</span>
        </div>
      </div>
    </section>
  )
}
