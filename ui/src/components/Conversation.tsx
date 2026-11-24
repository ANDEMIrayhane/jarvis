import { useEffect, useState } from 'react'
import { ArrowUp, Mic, Square } from 'lucide-react'
import type { ChatMessage, MissionInfo } from '../types'

type Props = {
  messages: ChatMessage[]
  input: string
  onInput: (value: string) => void
  onSend: () => void
  onListen: () => void
  listening: boolean
  presence: string
  pendingAction: string | null
  mission: MissionInfo | null
  onConfirm: () => void
  onCancel: () => void
  onMissionNext: (confirmed: boolean) => void
  onMissionUndo: () => void
  onMissionCancel: () => void
}

const STATUS: Record<string, string> = {
  pending: '○',
  done: '✓',
  failed: '!',
  undone: '↶',
}

export function Conversation({
  messages,
  input,
  onInput,
  onSend,
  onListen,
  listening,
  presence,
  pendingAction,
  mission,
  onConfirm,
  onCancel,
  onMissionNext,
  onMissionUndo,
  onMissionCancel,
}: Props) {
  const [confirmStep, setConfirmStep] = useState(false)

  useEffect(() => {
    setConfirmStep(false)
  }, [mission?.id, mission?.index])

  const active = mission?.state === 'running' && mission.steps.length > 0
  const current = active ? mission.steps[mission.index] : null

  return (
    <section className="panel conversation" aria-label="Conversation">
      <header className="panel-head">
        <div>
          <span className="eyebrow">LIVE CONVERSATION</span>
          <h2>Dialogue</h2>
        </div>
        <span className="panel-badge">FR · LOCAL</span>
      </header>

      <div className="messages" role="log" aria-live="polite">
        {messages.length === 0 && !active && (
          <div className="empty-state">
            <span className="empty-icon">◈</span>
            <strong>Le noyau est en veille.</strong>
            <p>Écris une demande ou active le micro. Les actions sensibles demanderont confirmation.</p>
          </div>
        )}
        {messages.slice(-12).map((message) => (
          <div className={`message ${message.role} ${message.level ?? ''}`} key={message.id}>
            <span className="message-avatar">{message.role === 'jarvis' ? '◈' : '●'}</span>
            <div className="message-body">
              <div className="message-meta">
                <span>{message.role === 'jarvis' ? 'JARVIS' : 'VOUS'}</span>
                <time>{message.at}</time>
              </div>
              <p>{message.text}{message.streaming && <span className="caret" aria-label="réponse en cours" />}</p>
              {message.pending_action && (
                <div className="inline-actions">
                  <button className="tiny primary" onClick={onConfirm}>Confirmer</button>
                  <button className="tiny" onClick={onCancel}>Annuler</button>
                </div>
              )}
            </div>
          </div>
        ))}
        {presence === 'think' && !messages.some((message) => message.streaming) && (
          <div className="message jarvis thinking">
            <span className="message-avatar">◈</span>
            <div className="message-body"><span className="dots"><i /><i /><i /></span></div>
          </div>
        )}
        {active && mission && (
          <div className="mission-card">
            <div className="mission-head">
              <span>MISSION · {mission.id}</span>
              <span>ÉTAPE {mission.index + 1}/{mission.steps.length}</span>
            </div>
            <ol className="mission-steps">
              {mission.steps.map((step, index) => (
                <li key={index} className={step.status}>
                  <span>{STATUS[step.status] ?? '·'}</span>
                  <span>{step.label}</span>
                </li>
              ))}
            </ol>
            {current && <p className="mission-current">À faire : {current.label}</p>}
            <div className="inline-actions">
              {!confirmStep ? (
                <button className="tiny primary" onClick={() => setConfirmStep(true)}>Étape suivante</button>
              ) : (
                <>
                  <button className="tiny primary" onClick={() => { setConfirmStep(false); onMissionNext(true) }}>Confirmer l'étape</button>
                  <button className="tiny" onClick={() => setConfirmStep(false)}>Retour</button>
                </>
              )}
              <button className="tiny" onClick={onMissionUndo}>Annuler la dernière</button>
              <button className="tiny" onClick={onMissionCancel}>Abandonner</button>
            </div>
          </div>
        )}
      </div>

      {pendingAction && (
        <div className="pending-banner">
          <span>Action en attente de confirmation</span>
          <button className="tiny primary" onClick={onConfirm}>Confirmer</button>
          <button className="tiny" onClick={onCancel}>Annuler</button>
        </div>
      )}

      <div className="composer">
        <button
          className={`mic-button ${listening ? 'active' : ''}`}
          onClick={onListen}
          aria-label={listening ? 'Arrêter l’écoute' : 'Activer le microphone'}
          title={listening ? 'Écoute en cours' : 'Écouter (microphone)'}
        >
          {listening ? <Square size={17} /> : <Mic size={18} />}
        </button>
        <input
          value={input}
          onChange={(event) => onInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') onSend()
          }}
          placeholder="Écris à Jarvis…"
          aria-label="Message à Jarvis"
        />
        <button className="send-button" onClick={onSend} aria-label="Envoyer">
          <ArrowUp size={18} />
        </button>
      </div>
      <p className="composer-hint">Entrée pour envoyer · /help · /note · /tache · /history · /mission next</p>
    </section>
  )
}
