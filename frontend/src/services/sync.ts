/** État de synchronisation Neo4j renvoyé (ou non) par l'API. */
export type SyncState = { status: 'ok' | 'failed' | 'unknown'; warning?: string }

const SYNC_ERROR_KEYS = [
  'sync_error', 'synchronisation_error', 'synchronization_error',
  'sync_warning', 'avertissement_synchronisation', 'erreur_synchronisation',
]
const SYNC_OK_KEYS = [
  'synchronise', 'synchronized', 'synced', 'sync_ok', 'synchronisation_reussie',
  'ok', 'success', 'reussi',
]
const SYNC_STATUS_KEYS = ['sync_status', 'synchronisation_status', 'statut_synchronisation']
const SYNC_FAILED_VALUES = ['failed', 'failure', 'error', 'echec', 'échec', 'ko', 'false']

/**
 * Lit défensivement l'état de synchronisation Neo4j dans une réponse API,
 * quel que soit le nom exact du champ renvoyé par le backend. Sans champ
 * explicite, l'état est « unknown » : on ne prétend jamais que c'est
 * synchronisé si le serveur ne l'a pas confirmé.
 */
export function syncStateFrom(data: unknown): SyncState {
  if (!data || typeof data !== 'object') return { status: 'unknown' }
  const root = data as Record<string, unknown>
  const scopes = [root, root.sync, root.synchronisation, root.synchronization]
    .filter((scope): scope is Record<string, unknown> =>
      Boolean(scope) && typeof scope === 'object')
  for (const scope of scopes) {
    for (const key of SYNC_ERROR_KEYS) {
      const value = scope[key]
      if (typeof value === 'string' && value.trim())
        return { status: 'failed', warning: value.trim() }
      if (value === true) return { status: 'failed' }
    }
    for (const key of SYNC_OK_KEYS) {
      if (scope[key] === false) return { status: 'failed' }
    }
    for (const key of SYNC_STATUS_KEYS) {
      const value = scope[key]
      if (typeof value === 'string' && SYNC_FAILED_VALUES.includes(value.trim().toLowerCase()))
        return { status: 'failed' }
    }
  }
  for (const scope of scopes) {
    for (const key of SYNC_OK_KEYS) {
      if (scope[key] === true) return { status: 'ok' }
    }
  }
  return { status: 'unknown' }
}

