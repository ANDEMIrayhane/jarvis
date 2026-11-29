import assert from 'node:assert/strict'
import test from 'node:test'

const { appendToken } = await import('../src/stream.ts')

function bubble(id, text = '', streaming = true) {
  return { id, role: 'jarvis', text, at: '12:00', streaming }
}

test('les tokens vont à la plus ancienne bulle encore en flux', () => {
  const messages = [bubble(1), bubble(2), { id: 3, role: 'user', text: 'deuxième envoi', at: '12:01' }]
  const next = appendToken(messages, 'Bon')
  assert.equal(next[0].text, 'Bon')
  assert.equal(next[1].text, '')
  assert.equal(next[2].text, 'deuxième envoi')
})

test('une bulle terminée ne reçoit plus de token', () => {
  const messages = [bubble(1, 'déjà répondu', false), bubble(2)]
  const next = appendToken(messages, 'jour')
  assert.equal(next[0].text, 'déjà répondu')
  assert.equal(next[1].text, 'jour')
})

test('sans bulle en flux ni token, la liste n’est pas modifiée', () => {
  const messages = [bubble(1, 'fini', false)]
  assert.equal(appendToken(messages, ''), messages)
  assert.equal(appendToken(messages, 'ignoré'), messages)
})
