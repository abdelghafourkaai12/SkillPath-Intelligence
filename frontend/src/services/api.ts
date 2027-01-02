import axios from 'axios'

export const api = axios.create({
  baseURL: '/backend',
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Cross-page consistency: any successful create/update/delete broadcasts
// an event; the Dashboard (and any mounted page) refetches immediately,
// so no page ever shows stale counts or lists after a write elsewhere.
api.interceptors.response.use((response) => {
  const method = (response.config.method ?? 'get').toLowerCase()
  if (['post', 'put', 'patch', 'delete'].includes(method)) {
    window.dispatchEvent(new CustomEvent('skillpath:data-changed'))
  }
  return response
})

export const apiEndpoints = {
  health: '/health',
  students: '/etudiants',
  activeStudents: '/etudiants?statut=actif',
  formations: '/formations',
  metiers: '/metiers',
  competences: '/competences',
  recommendations: (id: string) => `/etudiants/${id}/recommandations`,
  gaps: (id: string) => `/etudiants/${id}/lacunes`,
  learningPath: (id: string) => `/etudiants/${id}/parcours`,
  studentGraph: (id: string) => `/graph/etudiants/${id}`,
}
