import { useEffect, useMemo, useState } from 'react'
import {
  ArrowUpRight, BookOpen, GraduationCap, Search, Sparkles,
  Target, UserRound, BrainCircuit, Clock3, Route, CheckCircle2,
  AlertCircle, Network
} from 'lucide-react'
import { api, apiEndpoints } from '../services/api'
import { syncStateFrom, type SyncState } from '../services/sync'
import {
  AddButton, ConfirmDelete, ItemActions, StudentForm, SyncNotice, Toast, type MetierItem,
} from './Crud'

type Skill = { name: string; level: number }

type Student = {
  id: string
  name: string
  email: string
  current_skills: Skill[]
  completed_formations: string[]
  target_metier: string
  statut?: string
  graph_enabled?: boolean
}

type Formation = {
  id: string
  code: string
  title: string
  description: string
  level: string
  duration: number
  skills_taught: string[]
  prerequisites: string[]
}

type Metier = { id: string; code: string; title: string }

type Gap = {
  competence: string
  niveau_requis: number
  niveau_actuel: number
  niveau_manquant: number
}

type Recommendation = {
  formation: Formation
  parcours: Formation[]
  lacunes_couvertes: string[]
  prerequis: string[]
  explication: string
  chemin?: {
    nodes: Array<{ id: string; labels: string[]; properties: Record<string, unknown> }>
    relationships: Array<{ id: string; type: string; start_node: string; end_node: string }>
  }
}

type Assessment = Gap & { statut: 'suffisant' | 'a_developper' }

type CareerAlternative = {
  code: string
  title: string
  compatibilite: number
  competences_suffisantes: Assessment[]
  competences_a_developper: Assessment[]
  explication: string
}

type Progression = {
  formations_terminees: string[]
  formations_restantes: string[]
  codes_inconnus: string[]
  pourcentage: number
}

type LearningPath = {
  etudiant_id: string
  metier_cible: string
  formations: Formation[]
  duree_totale: number
  synchronise?: boolean
  avertissement?: string | null
  raison?: string | null
  progression?: Progression
}

function extractArray<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[]
  if (data && typeof data === 'object') {
    const value = data as Record<string, unknown>
    if (Array.isArray(value.value)) return value.value as T[]
    if (Array.isArray(value.recommendations)) return value.recommendations as T[]
    if (Array.isArray(value.recommandations)) return value.recommandations as T[]
  }
  return []
}

const isArchived = (student: Student) =>
  ['archive', 'archived', 'archivé'].includes((student.statut ?? '').trim().toLowerCase())

type StatutFilter = 'actif' | 'archive' | 'all'
const PAGE_SIZE = 80

export default function StudentUniverse() {
  const [students, setStudents] = useState<Student[]>([])
  const [formations, setFormations] = useState<Formation[]>([])
  const [metiers, setMetiers] = useState<Metier[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  const [gaps, setGaps] = useState<Gap[]>([])
  const [evaluation, setEvaluation] = useState<Assessment[]>([])
  const [alternative, setAlternative] = useState<CareerAlternative | null>(null)
  const [analysisNotice, setAnalysisNotice] = useState<string | null>(null)
  const [zeroReason, setZeroReason] = useState<string | null>(null)
  const [recommendations, setRecommendations] = useState<Recommendation[]>([])
  const [learningPath, setLearningPath] = useState<LearningPath | null>(null)
  const [intelligenceLoading, setIntelligenceLoading] = useState(false)
  const [intelligenceError, setIntelligenceError] = useState(false)
  const [editing, setEditing] = useState<Student | null | undefined>(undefined)
  const [deleting, setDeleting] = useState<Student | null>(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [toast, setToast] = useState('')
  const [sync, setSync] = useState<SyncState | null>(null)
  const [toastWarning, setToastWarning] = useState(false)
  const [statutFilter, setStatutFilter] = useState<StatutFilter>('actif')
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)
  const [analysisSyncFailed, setAnalysisSyncFailed] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let active = true

    setLoading(true)
    setError(false)
    Promise.all([
      api.get(apiEndpoints.students),
      api.get(apiEndpoints.formations),
      api.get(apiEndpoints.metiers),
    ])
      .then(([studentRes, formationRes, metierRes]) => {
        if (!active) return
        const studentData = extractArray<Student>(studentRes.data)
        setStudents(studentData)
        setFormations(extractArray<Formation>(formationRes.data))
        setMetiers(extractArray<Metier>(metierRes.data))
        // Garder l'étudiant sélectionné après un ajout/édition/suppression
        // au lieu de revenir systématiquement au premier de la liste.
        setSelectedId((current) =>
          studentData.some((student) => student.id === current)
            ? current
            : studentData.find((student) => !isArchived(student))?.id ??
              studentData[0]?.id ?? '')
      })
      .catch(() => {
        if (active) setError(true)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => { active = false }
  }, [reloadKey])

  useEffect(() => {
    if (!selectedId) return
    const current = students.find((student) => student.id === selectedId)
    if (current && isArchived(current)) {
      // Archived learners stay in MongoDB but are not in the Neo4j graph:
      // analysing them would wrongly show "no gaps".
      setGaps([]); setEvaluation([]); setAlternative(null); setRecommendations([]); setLearningPath(null)
      setIntelligenceLoading(false); setIntelligenceError(false)
      setAnalysisSyncFailed(false)
      setAnalysisNotice(
        'Étudiant archivé : il n’est pas dans le graphe Neo4j, donc pas d’analyse ' +
        'de lacunes ni de recommandations. Repassez son statut à « Actif » pour l’analyser.')
      setZeroReason(null)
      return
    }

    let active = true
    setIntelligenceLoading(true)
    setIntelligenceError(false)
    setGaps([])
    setEvaluation([])
    setAlternative(null)
    setRecommendations([])
    setLearningPath(null)

    Promise.all([
      api.get(apiEndpoints.gaps(selectedId)),
      api.get(apiEndpoints.recommendations(selectedId)),
      api.get(apiEndpoints.learningPath(selectedId)),
    ])
      .then(([gapsRes, recommendationsRes, pathRes]) => {
        if (!active) return
        setGaps(extractArray<Gap>(gapsRes.data))
        const recoData = recommendationsRes.data as {
          evaluation?: Assessment[]; metier_alternatif?: CareerAlternative | null
        }
        setEvaluation(recoData.evaluation ?? [])
        setAlternative(recoData.metier_alternatif ?? null)
        setRecommendations(extractArray<Recommendation>(recommendationsRes.data))
        setLearningPath(pathRes.data as LearningPath)
        const syncFailure = [gapsRes.data, recommendationsRes.data, pathRes.data]
          .map((data) => syncStateFrom(data))
          .find((state) => state.status === 'failed')
        setAnalysisSyncFailed(Boolean(syncFailure))
        setAnalysisNotice(
          syncFailure
            ? `Synchronisation Neo4j incomplète${syncFailure.warning ? ` : ${syncFailure.warning}` : ''}` +
              ' — cette analyse peut ne pas refléter les dernières données MongoDB.'
            : (recommendationsRes.data as { avertissement?: string | null })?.avertissement
              ?? (pathRes.data as LearningPath)?.avertissement ?? null)
        setZeroReason(
          (recommendationsRes.data as { raison?: string | null })?.raison
          ?? (pathRes.data as LearningPath)?.raison ?? null)
      })
      .catch(() => {
        if (active) setIntelligenceError(true)
      })
      .finally(() => {
        if (active) setIntelligenceLoading(false)
      })

    return () => { active = false }
  }, [selectedId, students])

  useEffect(() => {
    const refresh = () => setReloadKey((key) => key + 1)
    window.addEventListener('focus', refresh)
    return () => window.removeEventListener('focus', refresh)
  }, [])

  const activeCount = students.filter((student) => !isArchived(student)).length
  const archivedCount = students.length - activeCount

  const filteredStudents = useMemo(() => {
    const term = search.trim().toLowerCase()
    return students.filter((student) => {
      if (statutFilter === 'actif' && isArchived(student)) return false
      if (statutFilter === 'archive' && !isArchived(student)) return false
      if (!term) return true
      return student.name.toLowerCase().includes(term) ||
        student.email.toLowerCase().includes(term)
    })
  }, [students, search, statutFilter])


  const selectedStudent = students.find((student) => student.id === selectedId)
  const target = metiers.find((metier) => metier.code === selectedStudent?.target_metier)
  const completedFormations = formations.filter((formation) =>
    (selectedStudent?.completed_formations ?? []).includes(formation.code)
  )

  const showToast = (message: string, warning = false) => {
    setToast(message); setToastWarning(warning)
    window.setTimeout(() => setToast(''), warning ? 8000 : 4000)
  }

  const afterChange = (message: string, syncState?: SyncState) => {
    setEditing(undefined); setDeleting(null)
    setSync(syncState ?? { status: 'unknown' })
    showToast(
      syncState?.status === 'failed'
        ? `${message} Synchronisation Neo4j en échec — voir l’avertissement.`
        : message,
      syncState?.status === 'failed',
    )
    setReloadKey((key) => key + 1)
  }

  const confirmDelete = async () => {
    if (!deleting) return
    setDeleteBusy(true)
    try {
      const response = await api.delete(`/etudiants/${deleting.id}`)
      if (selectedId === deleting.id) setSelectedId('')
      afterChange('Étudiant supprimé.', syncStateFrom(response.data))
    } catch {
      showToast('Suppression impossible, réessayez.', true)
    } finally { setDeleteBusy(false) }
  }

  const totalGap = gaps.reduce((sum, gap) => sum + gap.niveau_manquant, 0)
  const graphNodeCount = recommendations.reduce(
    // chemin peut arriver sans nodes (ancienne forme {paths}) : ne jamais planter.
    (sum, recommendation) => sum + (recommendation.chemin?.nodes?.length ?? 0), 0
  )

  return (
    <section className="universe-section" id="student-universe">
      <div className="universe-heading">
        <div>
          <span className="section-kicker">EXPLORE THE HUMAN DIMENSION</span>
          <h2>Every learner. <span>A unique universe.</span></h2>
          <p>Explore real student profiles, skills and learning journeys.</p>
        </div>
        <div className="universe-heading-actions">
          <div className="universe-count">
            <UserRound size={16} />
            {loading ? 'SYNCING DATA' : `${activeCount.toLocaleString()} ACTIVE LEARNERS`}
          </div>
          <AddButton label="Ajouter un étudiant" onClick={() => setEditing(null)} />
        </div>
      </div>
      {sync && <SyncNotice sync={sync} />}

      {error ? (
        <div className="universe-state">
          Unable to load the student universe. Check the API connection.
          <button type="button" className="graph-retry"
            onClick={() => setReloadKey((key) => key + 1)}>Retry</button>
        </div>
      ) : loading ? (
        <div className="universe-state">Synchronizing learner data...</div>
      ) : (
        <div className="universe-layout">
          <aside className="student-explorer">
            <div className="explorer-title">
              <span>LEARNER DIRECTORY</span>
              <span>{filteredStudents.length.toString().padStart(3, '0')}</span>
            </div>

            <div className="statut-filter" role="group" aria-label="Filter by status">
              {([
                ['actif', `Active · ${activeCount}`],
                ['archive', `Archived · ${archivedCount}`],
                ['all', `All · ${students.length}`],
              ] as Array<[StatutFilter, string]>).map(([value, label]) => (
                <button type="button" key={value}
                  className={statutFilter === value ? 'selected' : ''}
                  aria-pressed={statutFilter === value}
                  onClick={() => { setStatutFilter(value); setVisibleCount(PAGE_SIZE) }}>
                  {label}
                </button>
              ))}
            </div>

            <div className="student-search">
              <Search size={15} />
              <input
                value={search}
                onChange={(event) => { setSearch(event.target.value); setVisibleCount(PAGE_SIZE) }}
                placeholder="Find a learner..."
              />
            </div>

            <div className="student-list">
              {filteredStudents.slice(0, visibleCount).map((student) => (
                <div className="student-item-row" key={student.id}>
                  <button
                    className={`student-item ${selectedId === student.id ? 'selected' : ''}`}
                    onClick={() => setSelectedId(student.id)}
                  >
                    <span className="student-avatar">{student.name.charAt(0).toUpperCase()}</span>
                    <span className="student-item-copy">
                      <strong className="bidi-isolate">{student.name}</strong>
                      <small>{student.target_metier || 'Career not defined'}{isArchived(student) ? ' · Archived' : ''}</small>
                    </span>
                    <ArrowUpRight size={14} />
                  </button>
                  <ItemActions name={student.name}
                    onEdit={() => setEditing(student)} onDelete={() => setDeleting(student)} />
                </div>
              ))}
              {filteredStudents.length === 0 && (
                <div className="empty-students">No learners found.</div>
              )}
            </div>
            {filteredStudents.length > visibleCount && (
              <button type="button" className="student-show-more"
                onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>
                Show more ({visibleCount} of {filteredStudents.length})
              </button>
            )}
            <div className="directory-note">
              SHOWING {Math.min(visibleCount, filteredStudents.length)} OF {filteredStudents.length} PROFILES
            </div>
          </aside>

          {filteredStudents.length === 0 ? (
            <div className="student-profile student-profile-empty">
              <Search size={25} />
              <h3>No learners match this search</h3>
              <p>
                Nothing in the {statutFilter === 'archive' ? 'archived' : statutFilter === 'all' ? 'full' : 'active'}{' '}
                directory matches “{search}”. The previous profile is hidden so it
                cannot be mistaken for a result.
              </p>
              <button type="button" className="graph-retry"
                onClick={() => { setSearch(''); setStatutFilter('actif') }}>
                Clear search
              </button>
            </div>
          ) : selectedStudent && (
            <div className="student-profile">
              {!filteredStudents.some((student) => student.id === selectedStudent.id) && (
                <div className="crud-sync-notice" role="status">
                  <AlertCircle size={16} />
                  <span>
                    This profile is not part of the current search results — it is
                    the learner you selected before searching.
                  </span>
                </div>
              )}
              <div className="profile-topline">
                <span><span className="profile-live-dot" /> PROFILE CONNECTED</span>
                <span>REF / {selectedStudent.id.slice(-8).toUpperCase()}</span>
              </div>

              <div className="profile-identity">
                <div className="profile-orb">
                  <span>{selectedStudent.name.charAt(0).toUpperCase()}</span>
                  <div className="profile-orb-ring" />
                </div>
                <div>
                  <span className="profile-label">LEARNER PROFILE</span>
                  <h3 className="bidi-isolate">{selectedStudent.name}</h3>
                  <p className="bidi-isolate" dir="ltr">{selectedStudent.email}</p>
                </div>
              </div>

              <div className="profile-target">
                <div className="target-icon"><Target size={19} /></div>
                <div>
                  <span>CAREER DESTINATION</span>
                  <strong>{target?.title ?? selectedStudent.target_metier ?? 'Not defined'}</strong>
                </div>
                <Sparkles size={17} />
              </div>

              <div className="profile-content-grid">
                <div className="profile-panel">
                  <div className="panel-heading">
                    <span><Sparkles size={15} /> CURRENT SKILLS</span>
                    <small>{(selectedStudent.current_skills ?? []).length} DETECTED</small>
                  </div>
                  {(selectedStudent.current_skills ?? []).length ? (
                    (selectedStudent.current_skills ?? []).map((skill) => (
                      <div className="skill-row" key={skill.name}>
                        <div className="skill-info">
                          <span className="bidi-isolate">{skill.name}</span>
                          <strong>LVL {skill.level}/5</strong>
                        </div>
                        <div className="skill-track">
                          <div className="skill-progress" style={{ width: `${Math.min(100, Math.max(0, skill.level) / 5 * 100)}%` }} />
                        </div>
                      </div>
                    ))
                  ) : (
                    <p className="panel-empty">No skills recorded yet.</p>
                  )}
                </div>

                <div className="profile-panel">
                  <div className="panel-heading">
                    <span><BookOpen size={15} /> COMPLETED PATHS</span>
                    <small>{completedFormations.length} COMPLETED</small>
                  </div>
                  {completedFormations.length ? (
                    completedFormations.map((formation) => (
                      <div className="completed-course" key={formation.id}>
                        <div className="course-check">✓</div>
                        <div>
                          <strong className="bidi-isolate">{formation.title}</strong>
                          <small>{formation.code} · {formation.duration} HOURS</small>
                        </div>
                      </div>
                    ))
                  ) : (
                    <p className="panel-empty">No completed formations recorded.</p>
                  )}
                  {(learningPath?.progression?.codes_inconnus?.length ?? 0) > 0 && (
                    <p className="panel-empty">
                      Codes hors catalogue à corriger :{' '}
                      {learningPath?.progression?.codes_inconnus.join(', ')}
                    </p>
                  )}
                  {learningPath?.progression && (
                    <p className="panel-empty">
                      Progression : {learningPath.progression.formations_terminees.length} terminée(s),{' '}
                      {learningPath.progression.formations_restantes.length} restante(s)
                      {' '}({learningPath.progression.pourcentage} %)
                    </p>
                  )}
                </div>
              </div>

              <div className="profile-footer">
                <GraduationCap size={16} />
                <span>LEARNING DATA FROM SKILLPATH DATABASE</span>
                <span className="profile-footer-id">MONGODB / LIVE</span>
              </div>

              <section className="intelligence-section">
                <div className="intelligence-heading">
                  <div>
                    <span className="section-kicker">PERSONALIZED LEARNING ENGINE</span>
                    <h3><BrainCircuit size={23} /> Intelligence Studio</h3>
                    <p>Skill gap analysis and graph-powered learning recommendations.</p>
                  </div>
                  <span className="intelligence-status">
                    <span className="profile-live-dot" /> {intelligenceLoading ? 'ANALYZING' : 'ENGINE READY'}
                  </span>
                </div>

                {intelligenceLoading ? (
                  <div className="intelligence-state">
                    <Sparkles size={20} /> Analyzing skills and building the learning journey...
                  </div>
                ) : intelligenceError ? (
                  <div className="intelligence-state intelligence-error">
                    <AlertCircle size={20} /> Unable to load intelligence data for this learner.
                  </div>
                ) : (
                  <>
                    {analysisNotice && (
                      <div className={`crud-sync-notice ${analysisSyncFailed ? 'crud-sync-failed' : ''}`}
                        role={analysisSyncFailed ? 'alert' : 'status'}>
                        <AlertCircle size={16} /> <span>{analysisNotice}</span>
                      </div>
                    )}
                    {!isArchived(selectedStudent) && (<>
                    <div className="intelligence-metrics">
                      <div className="intelligence-metric">
                        <span>SKILL GAPS</span>
                        <strong>{gaps.length}</strong>
                        <small>Competencies to improve</small>
                      </div>
                      <div className="intelligence-metric">
                        <span>MISSING LEVELS</span>
                        <strong>{totalGap}</strong>
                        <small>Total proficiency points</small>
                      </div>
                      <div className="intelligence-metric">
                        <span>RECOMMENDATIONS</span>
                        <strong>{recommendations.length}</strong>
                        <small>Suggested formations</small>
                      </div>
                      <div className="intelligence-metric">
                        <span>LEARNING TIME</span>
                        <strong>{learningPath?.duree_totale ?? 0}<small>h</small></strong>
                        <small>Estimated total duration</small>
                      </div>
                    </div>

                    <div className="intelligence-panel">
                      <div className="intelligence-panel-heading">
                        <div>
                          <span className="section-kicker">01 / COMPETENCY ANALYSIS</span>
                          <h4><Target size={17} /> Identified skill gaps</h4>
                        </div>
                        <span>{gaps.length} GAPS FOUND</span>
                      </div>

                      {evaluation.some((item) => item.statut === 'suffisant') && (
                        <div className="assessment-sufficient">
                          <span>Already sufficient — not repeated in your roadmap</span>
                          <div className="recommendation-skills">
                            {evaluation.filter((item) => item.statut === 'suffisant').map((item) => (
                              <span key={item.competence}>
                                {item.competence} · {item.niveau_actuel}/{item.niveau_requis}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {gaps.length ? (
                        <div className="gap-list">
                          {gaps.map((gap) => (
                            <div className="gap-item" key={gap.competence}>
                              <div className="gap-info">
                                <strong className="bidi-isolate">{gap.competence}</strong>
                                <span>{gap.niveau_actuel}/{gap.niveau_requis} current level</span>
                              </div>
                              <div className="gap-track">
                                <div className="gap-current" style={{ width: `${Math.min(100, gap.niveau_actuel / Math.max(1, gap.niveau_requis) * 100)}%` }} />
                              </div>
                              <span className="gap-missing">-{gap.niveau_manquant} LVL</span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="panel-empty">{zeroReason ?? 'No skill gaps detected for this learner.'}</p>
                      )}
                    </div>

                    <div className="intelligence-panel">
                      <div className="intelligence-panel-heading">
                        <div>
                          <span className="section-kicker">02 / GRAPH-BASED MATCHING</span>
                          <h4><Network size={17} /> Recommended formations</h4>
                        </div>
                        <span>{recommendations.length} MATCHES</span>
                      </div>

                      {recommendations.length ? (
                        <div className="recommendation-grid">
                          {recommendations.map((recommendation, index) => (
                            <article className="recommendation-card" key={recommendation.formation?.id ?? recommendation.formation?.code ?? index}>
                              <div className="recommendation-top">
                                <span className="recommendation-index">{String(index + 1).padStart(2, '0')}</span>
                                <span className="recommendation-level">{recommendation.formation?.level}</span>
                              </div>
                              <h5 className="bidi-isolate">{recommendation.formation?.title}</h5>
                              <p className="bidi-isolate">{recommendation.formation?.description}</p>
                              <div className="recommendation-meta">
                                <span><Clock3 size={13} /> {recommendation.formation?.duration} HOURS</span>
                                <span>{recommendation.formation?.code}</span>
                              </div>
                              <div className="recommendation-skills">
                                {recommendation.lacunes_couvertes?.map((skill) => (
                                  <span key={skill}>{skill}</span>
                                ))}
                              </div>
                              <div className="recommendation-reason">
                                <Sparkles size={14} />
                                <span className="bidi-isolate">{recommendation.explication}</span>
                              </div>
                              {recommendation.prerequis?.length > 0 && (
                                <div className="recommendation-prereq">
                                  Prerequisites: {recommendation.prerequis.join(' · ')}
                                </div>
                              )}
                            </article>
                          ))}
                        </div>
                      ) : (
                        <p className="panel-empty">{zeroReason ?? 'No recommendations available for this learner.'}</p>
                      )}
                    </div>

                    {alternative && (
                      <div className="intelligence-panel alternative-panel">
                        <div className="intelligence-panel-heading">
                          <div>
                            <span className="section-kicker">ALTERNATIVE PATH</span>
                            <h4><Sparkles size={17} /> Also compatible: {alternative.title}</h4>
                          </div>
                          <span>{alternative.compatibilite} % MATCH</span>
                        </div>
                        <div className="recommendation-skills">
                          {alternative.competences_suffisantes.map((item) => (
                            <span key={item.competence}>
                              {item.competence} · {item.niveau_actuel}/{item.niveau_requis}
                            </span>
                          ))}
                        </div>
                        <p className="alternative-explanation bidi-isolate">{alternative.explication}</p>
                        <p className="panel-empty">
                          Your chosen objective stays {target?.title ?? selectedStudent.target_metier} —
                          this alternative changes nothing unless you decide it.
                        </p>
                      </div>
                    )}

                    <div className="intelligence-panel roadmap-panel">
                      <div className="intelligence-panel-heading">
                        <div>
                          <span className="section-kicker">03 / PERSONALIZED ROADMAP</span>
                          <h4><Route size={17} /> Your learning journey</h4>
                        </div>
                        <span>{learningPath?.formations?.length ?? 0} STEPS</span>
                      </div>

                      <div className="roadmap-summary">
                        <div>
                          <span>CAREER OBJECTIVE</span>
                          <strong>{learningPath?.metier_cible ?? target?.title ?? 'Not defined'}</strong>
                        </div>
                        <div>
                          <span>TOTAL DURATION</span>
                          <strong>{learningPath?.duree_totale ?? 0} hours</strong>
                        </div>
                      </div>

                      {learningPath?.formations?.length ? (
                        <div className="roadmap-list">
                          {learningPath.formations.map((formation, index) => (
                            <div className="roadmap-step" key={formation.id ?? formation.code}>
                              <div className="roadmap-marker">
                                {completedFormations.some((item) => item.code === formation.code)
                                  ? <CheckCircle2 size={17} />
                                  : <span>{String(index + 1).padStart(2, '0')}</span>}
                              </div>
                              <div className="roadmap-step-content">
                                <div className="roadmap-step-top">
                                  <div>
                                    <strong className="bidi-isolate">{formation.title}</strong>
                                    <small>{formation.code} · {formation.level}</small>
                                  </div>
                                  <span><Clock3 size={13} /> {formation.duration}h</span>
                                </div>
                                <p>{formation.skills_taught?.join(' · ')}</p>
                                {formation.prerequisites?.length > 0 && (
                                  <small className="roadmap-prerequisites">
                                    Prerequisites: {formation.prerequisites.join(', ')}
                                  </small>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="panel-empty">{zeroReason ?? 'No learning path available.'}</p>
                      )}
                    </div>

                    </>)}
                    <div className="intelligence-footnote">
                      <Network size={14} />
                      GRAPH ANALYSIS · {graphNodeCount} NODE REFERENCES · MONGODB + NEO4J
                    </div>
                  </>
                )}
              </section>
            </div>
          )}
        </div>
      )}
      {editing !== undefined && (
        <StudentForm item={editing} metiers={metiers as MetierItem[]}
          onClose={() => setEditing(undefined)} onSaved={afterChange} />
      )}
      {deleting && (
        <ConfirmDelete name={deleting.name} kind="l’étudiant" busy={deleteBusy}
          onCancel={() => setDeleting(null)} onConfirm={confirmDelete} />
      )}
      <Toast message={toast} warning={toastWarning} />
    </section>
  )
}
