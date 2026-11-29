import assert from 'node:assert/strict'
import test from 'node:test'

// Chaque variante charge une instance distincte du module : `isDemo` était une
// constante évaluée à l'import, précisément le défaut que ces tests couvrent.
async function loadApi(variant) {
  return import(`../src/api.ts?variant=${variant}`)
}

function useBridge(api) {
  globalThis.window = {
    pywebview: {
      api: {
        get_events: async () => JSON.stringify({ ok: true, events: [{ kind: 'from-bridge' }] }),
      },
    },
  }
  return api
}

test('un pont branché après le chargement remplace immédiatement l’aperçu', async () => {
  globalThis.window = {}
  const api = await loadApi('late')
  assert.equal(api.hasBridge(), false)

  useBridge(api)
  assert.equal(api.hasBridge(), true)
  const result = await api.callApi('get_events')
  assert.equal(result.events[0].kind, 'from-bridge')
})

test('un pont présent dès le chargement n’affiche jamais l’aperçu', async () => {
  const api = useBridge(await loadApi('early'))
  const result = await api.callApi('get_events')
  assert.equal(result.events[0].kind, 'from-bridge')
})

test('une méthode absente du pont n’est pas remplacée par une réponse de démonstration', async () => {
  const api = useBridge(await loadApi('missing'))
  const result = await api.callApi('get_dashboard')
  assert.equal(result.ok, false)
  assert.equal(result.code, 'bridge_error')
  assert.match(result.message, /absente du pont local/)
})

test('sans pont, l’aperçu reste explicitement identifié', async () => {
  globalThis.window = {}
  const api = await loadApi('demo')
  const result = await api.callApi('get_dashboard')
  assert.equal(result.ok, true)
  assert.equal(result.system.platform, 'Aperçu')
})
