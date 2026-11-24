import { motion } from 'motion/react'
import type { Presence } from '../types'

type Props = {
  state: Presence
  label: string
  detail: string
}

const LABELS: Record<Presence, string> = {
  idle: 'VEILLE',
  listen: 'ÉCOUTE',
  think: 'RÉFLEXION',
  speak: 'PAROLE',
  error: 'ANOMALIE',
}

export function PresenceCore({ state, label, detail }: Props) {
  return (
    <div className={`presence state-${state}`}>
      <div className="presence-stage">
        <motion.div
          className="halo halo-outer"
          animate={{ rotate: 360 }}
          transition={{ duration: 46, repeat: Infinity, ease: 'linear' }}
        />
        <motion.div
          className="halo halo-inner"
          animate={{ rotate: -360 }}
          transition={{ duration: 28, repeat: Infinity, ease: 'linear' }}
        />
        <div className="ticks" aria-hidden="true">
          {Array.from({ length: 48 }, (_, index) => (
            <i key={index} style={{ transform: `rotate(${index * 7.5}deg)` }} />
          ))}
        </div>
        <motion.div
          className="core"
          animate={{ scale: state === 'think' ? [1, 1.035, 1] : state === 'speak' ? [1, 1.02, 1] : 1 }}
          transition={{ duration: state === 'think' ? 2.4 : 1.1, repeat: state === 'idle' ? 0 : Infinity }}
        >
          <div className="core-glow" />
          <div className="core-ring" />
          <div className="core-glyph" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
        </motion.div>
        <motion.span
          className="satellite-dot dot-a"
          animate={{ rotate: 360 }}
          transition={{ duration: 18, repeat: Infinity, ease: 'linear' }}
        />
        <motion.span
          className="satellite-dot dot-b"
          animate={{ rotate: -360 }}
          transition={{ duration: 12, repeat: Infinity, ease: 'linear' }}
        />
      </div>
      <div className="presence-caption" aria-live="polite" aria-atomic="true">
        <span className="presence-label"><i /> {LABELS[state]}</span>
        <strong>{label}</strong>
        <p>{detail}</p>
      </div>
    </div>
  )
}
