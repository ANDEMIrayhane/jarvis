import type { ChatMessage } from './types'

/** Attribution des tokens de streaming.
 *
 * Le pont sérialise les appels `send_message` : la réponse en cours est toujours
 * la plus ancienne bulle encore marquée `streaming`. Cibler la dernière bulle
 * ferait apparaître les tokens de la première réponse dans la seconde.
 */
export function appendToken(messages: ChatMessage[], token: string): ChatMessage[] {
  if (!token) return messages
  const target = messages.find(
    (message) => message.role === 'jarvis' && message.streaming === true,
  )
  if (!target) return messages
  return messages.map((message) =>
    message.id === target.id ? { ...message, text: message.text + token } : message,
  )
}
