import { useEffect, useState } from 'react'
import {
  BookOpen,
  CheckCircle2,
  Clock3,
  GraduationCap,
  RefreshCw,
  Route,
  Target,
} from 'lucide-react'
import { api, apiEndpoints } from '../services/api'
import { syncStateFrom } from '../services/sync'
import StudentPicker from './StudentPicker'

type Student = {
  id: string
  name: string
  target_metier?: string
}

type Formation = {
  id?: string
  code?: string
  title: string
  description?: string
  level?: string
  duration?: number
  skills_taught?: string[]
  prerequisites?: string[]
}

type LearningPath = {
  etudiant_id: string
  metier_cible: string
  formations: Formation[]
  duree_totale: number
  synchronise?: boolean
  avertissement?: string | null
  raison?: string | null
  evaluation?: Array<{
    competence: string; niveau_actuel: number; niveau_requis: number
    statut: 'suffisant' | 'a_developper'
  }>
  metier_alternatif?: {
    title: string; compatibilite: number; explication: string
  } | null
  progression?: {
    formations_terminees: string[]
    formations_restantes: string[]
    codes_inconnus: string[]
    pourcentage: number
  }
}

function readArray<T>(value: unknown): T[] {
  if (Array.isArray(value)) return value as T[]

  if (value && typeof value === 'object') {
    const data = value as Record<string, unknown>
    for (const key of ['data', 'items', 'results', 'etudiants']) {
      if (Array.isArray(data[key])) return data[key] as T[]
    }
  }

  return []
}

function LearningPaths() {
  const [students, setStudents] = useState<Student[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [path, setPath] = useState<LearningPath | null>(null)
  const [studentsLoading, setStudentsLoading] = useState(true)
  const [pathLoading, setPathLoading] = useState(false)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const [studentsReloadKey, setStudentsReloadKey] = useState(0)
  const [studentsError, setStudentsError] = useState(false)

  useEffect(() => {
    let active = true

    async function loadStudents() {
      setStudentsLoading(true)
      setError('')

      try {
        const response = await api.get(apiEndpoints.activeStudents)
        const records = readArray<Record<string, unknown>>(response.data)
        const parsed = records
          .map((item) => ({
            id: String(item.id ?? item._id ?? ''),
            name: String(item.name ?? item.nom ?? 'Unnamed student'),
            target_metier: String(item.target_metier ?? ''),
          }))
          .filter((student) => student.id)

        if (!active) return
        setStudents(parsed)
        setStudentsError(false)
        setSelectedId((current) =>
          parsed.some((student) => student.id === current) ? current : parsed[0]?.id ?? '')
      } catch {
        if (active) {
          setStudentsError(true)
          setError('Unable to load students. Check that the backend is running.')
        }
      } finally {
        if (active) setStudentsLoading(false)
      }
    }

    void loadStudents()
    return () => { active = false }
  }, [studentsReloadKey])

  useEffect(() => {
    if (!selectedId) {
      setPath(null)
      return
    }

    let active = true

    async function loadPath() {
      setPathLoading(true)
      setPath(null)
      setError('')

      try {
        const response = await api.get(apiEndpoints.learningPath(selectedId))
        const payload = (response.data?.data ?? response.data) as LearningPath
        if (active) setPath(payload)
      } catch {
        if (active) setError('Unable to generate this learning path. Please try again.')
      } finally {
        if (active) setPathLoading(false)
      }
    }

    void loadPath()
    return () => { active = false }
  }, [selectedId, reloadKey])

  useEffect(() => {
    const refresh = () => {
      setStudentsReloadKey((key) => key + 1)
      setReloadKey((key) => key + 1)
    }
    window.addEventListener('focus', refresh)
    return () => window.removeEventListener('focus', refresh)
  }, [])

  const selectedStudent = students.find((student) => student.id === selectedId)

  return (
    <section className="page-content learning-paths-page">
      <div className="page-heading">
        <div>
          <span className="section-kicker">PERSONALIZED LEARNING</span>
          <h1>Learning paths<span>.</span></h1>
          <p>A structured learning journey generated from each student’s skills, completed courses and career objective.</p>
        </div>
        <div className="learning-paths-heading-icon">
          <Route size={22} />
          <span>ADAPTIVE ROADMAP</span>
        </div>
      </div>

      <div className="learning-paths-selector">
        <div className="learning-paths-selector-copy">
          <span className="section-kicker">LEARNER PROFILE</span>
          <strong>Select a student</strong>
          <small>The roadmap is generated for the selected learner.</small>
        </div>
        <StudentPicker
          students={students.map((student) => ({
            id: student.id, name: student.name, meta: student.target_metier,
          }))}
          value={selectedId}
          onChange={setSelectedId}
          disabled={studentsLoading}
          placeholder={studentsLoading ? 'Loading students…' : 'Search a student…'}
        />
      </div>

      {error && (
        <div className="learning-paths-state learning-paths-error" role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => studentsError
            ? setStudentsReloadKey((key) => key + 1)
            : setReloadKey((key) => key + 1)}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      )}

      {pathLoading && (
        <div className="learning-paths-state">
          <span className="learning-paths-spinner" />
          <p>Generating the personalized learning journey…</p>
        </div>
      )}

      {!studentsLoading && !pathLoading && !error && path && (
        <>
          <div className="learning-paths-overview">
            <div className="learning-paths-welcome">
              <span className="section-kicker">YOUR LEARNING JOURNEY</span>
              <h2 className="bidi-isolate">{selectedStudent?.name ?? 'Selected student'}</h2>
              <p>Recommended sequence based on the learner’s current profile.</p>
            </div>
            <div className="learning-paths-stats">
              <div>
                <span><Target size={14} /> CAREER OBJECTIVE</span>
                <strong>{path.metier_cible || selectedStudent?.target_metier || 'Not defined'}</strong>
              </div>
              <div>
                <span><Clock3 size={14} /> TOTAL DURATION</span>
                <strong>{path.duree_totale ?? 0} hours</strong>
              </div>
              <div>
                <span><BookOpen size={14} /> LEARNING STEPS</span>
                <strong>{path.formations?.length ?? 0} formations</strong>
              </div>
            </div>
          </div>

          {syncStateFrom(path).status === 'failed' ? (
            <div className="crud-sync-notice crud-sync-failed" role="alert">
              <span>
                Synchronisation Neo4j incomplète
                {syncStateFrom(path).warning ? ` : ${syncStateFrom(path).warning}` : ''}
                {' '}— ce parcours peut ne pas refléter les dernières données.
              </span>
            </div>
          ) : path.avertissement && (
            <div className="crud-sync-notice" role="status">
              <span>{path.avertissement}</span>
            </div>
          )}
          {path.progression && (
            <p className="panel-empty">
              Progression : {path.progression.formations_terminees.length} terminée(s),{' '}
              {path.progression.formations_restantes.length} restante(s)
              {' '}({path.progression.pourcentage} %)
              {path.progression.codes_inconnus.length > 0
                ? ` · Codes hors catalogue à corriger : ${path.progression.codes_inconnus.join(', ')}`
                : ''}
            </p>
          )}
          {path.evaluation?.some((item) => item.statut === 'suffisant') && (
            <p className="panel-empty">
              Already sufficient, excluded from this roadmap:{' '}
              {path.evaluation.filter((item) => item.statut === 'suffisant')
                .map((item) => `${item.competence} ${item.niveau_actuel}/${item.niveau_requis}`)
                .join(' · ')}
            </p>
          )}
          {path.metier_alternatif && (
            <p className="panel-empty bidi-isolate">
              Alternative path: {path.metier_alternatif.title} (
              {path.metier_alternatif.compatibilite} % match).{' '}
              {path.metier_alternatif.explication}
            </p>
          )}
          <div className="learning-paths-roadmap">
            <div className="learning-paths-section-heading">
              <div>
                <span className="section-kicker">RECOMMENDED SEQUENCE</span>
                <h3>Learning roadmap</h3>
              </div>
              <span>{path.formations?.length ?? 0} STEPS</span>
            </div>

            {path.formations?.length ? (
              <div className="roadmap-list">
                {path.formations.map((formation, index) => (
                  <article className="roadmap-step" key={formation.id ?? formation.code ?? `${formation.title}-${index}`}>
                    <div className="roadmap-marker"><span>{String(index + 1).padStart(2, '0')}</span></div>
                    <div className="roadmap-step-content">
                      <div className="roadmap-step-top">
                        <div>
                          <strong className="bidi-isolate">{formation.title}</strong>
                          <small>{[formation.code, formation.level].filter(Boolean).join(' · ')}</small>
                        </div>
                        <span><Clock3 size={13} /> {formation.duration ?? 0}h</span>
                      </div>
                      {formation.description && <p className="bidi-isolate">{formation.description}</p>}
                      {formation.skills_taught && formation.skills_taught.length > 0 && (
                        <div className="learning-paths-tags">
                          {formation.skills_taught.map((skill) => <span key={skill}>{skill}</span>)}
                        </div>
                      )}
                      {formation.prerequisites && formation.prerequisites.length > 0 && (
                        <small className="roadmap-prerequisites">Prerequisites: {formation.prerequisites.join(', ')}</small>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <div className="learning-paths-empty">
                <CheckCircle2 size={25} />
                <strong>No additional formations recommended</strong>
                <p>{path.raison ?? 'The engine did not identify any remaining skill gaps that require a course in the current catalogue.'}</p>
              </div>
            )}
          </div>
        </>
      )}

      {!studentsLoading && students.length === 0 && !error && (
        <div className="learning-paths-state">
          <GraduationCap size={24} />
          <p>No student records were returned by the backend.</p>
        </div>
      )}
    </section>
  )
}

export default LearningPaths
