import { ArrowUp, Mic, Square } from 'lucide-react'
import type { ChatMessage } from '../types'

type Props = {
  messages: ChatMessage[]
  input: string
  onInput: (value: string) => void
  onSend: () => void
  onListen: () => void
  listening: boolean
  presence: string
  pendingAction: string | null
  onConfirm: () => void
  onCancel: () => void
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
  onConfirm,
  onCancel,
}: Props) {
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
        {messages.length === 0 && (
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
              <p>{message.text}</p>
              {message.pending_action && (
                <div className="inline-actions">
                  <button className="tiny primary" onClick={onConfirm}>Confirmer</button>
                  <button className="tiny" onClick={onCancel}>Annuler</button>
                </div>
              )}
            </div>
          </div>
        ))}
        {presence === 'think' && (
          <div className="message jarvis thinking">
            <span className="message-avatar">◈</span>
            <div className="message-body"><span className="dots"><i /><i /><i /></span></div>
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
      <p className="composer-hint">Entrée pour envoyer · /help pour les commandes · /mode offline|online</p>
    </section>
  )
}
