import axios from 'axios'

export const api = axios.create({
  baseURL: '/backend',
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
})

export const apiEndpoints = {
  health: '/health',
  students: '/etudiants',
  activeStudents: '/etudiants?statut=actif',
  formations: '/formations',
  metiers: '/metiers',
  recommendations: (id: string) => `/etudiants/${id}/recommandations`,
  gaps: (id: string) => `/etudiants/${id}/lacunes`,
  learningPath: (id: string) => `/etudiants/${id}/parcours`,
  studentGraph: (id: string) => `/graph/etudiants/${id}`,
}
