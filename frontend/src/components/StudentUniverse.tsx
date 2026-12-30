import { useEffect, useMemo, useState } from 'react'
import {
  ArrowUpRight, BookOpen, GraduationCap, Search, Sparkles,
  Target, UserRound, BrainCircuit, Clock3, Route, CheckCircle2,
  AlertCircle, Network
} from 'lucide-react'
import { api, apiEndpoints } from '../services/api'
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

type LearningPath = {
  etudiant_id: string
  metier_cible: string
  formations: Formation[]
  duree_totale: number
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

export default function StudentUniverse() {
  const [students, setStudents] = useState<Student[]>([])
  const [formations, setFormations] = useState<Formation[]>([])
  const [metiers, setMetiers] = useState<Metier[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  const [gaps, setGaps] = useState<Gap[]>([])
  const [recommendations, setRecommendations] = useState<Recommendation[]>([])
  const [learningPath, setLearningPath] = useState<LearningPath | null>(null)
  const [intelligenceLoading, setIntelligenceLoading] = useState(false)
  const [intelligenceError, setIntelligenceError] = useState(false)
  const [editing, setEditing] = useState<Student | null | undefined>(undefined)
  const [deleting, setDeleting] = useState<Student | null>(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [toast, setToast] = useState('')
  const [dirty, setDirty] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let active = true

    Promise.all([
      api.get(apiEndpoints.activeStudents),
      api.get(apiEndpoints.formations),
      api.get(apiEndpoints.metiers),
    ])
      .then(([studentRes, formationRes, metierRes]) => {
        if (!active) return
        // Archived learners stay in MongoDB but are not in the graph:
        // analysing them would wrongly show "no gaps".
        const studentData = extractArray<Student>(studentRes.data)
          .filter((student) => student.statut !== 'archive' && student.graph_enabled !== false)
        setStudents(studentData)
        setFormations(extractArray<Formation>(formationRes.data))
        setMetiers(extractArray<Metier>(metierRes.data))
        setSelectedId(studentData[0]?.id ?? '')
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

    let active = true
    setIntelligenceLoading(true)
    setIntelligenceError(false)
    setGaps([])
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
        setRecommendations(extractArray<Recommendation>(recommendationsRes.data))
        setLearningPath(pathRes.data as LearningPath)
      })
      .catch(() => {
        if (active) setIntelligenceError(true)
      })
      .finally(() => {
        if (active) setIntelligenceLoading(false)
      })

    return () => { active = false }
  }, [selectedId])

  const filteredStudents = useMemo(() => {
    const term = search.trim().toLowerCase()
    if (!term) return students
    return students.filter((student) =>
      student.name.toLowerCase().includes(term) ||
      student.email.toLowerCase().includes(term)
    )
  }, [students, search])

  const selectedStudent = students.find((student) => student.id === selectedId)
  const target = metiers.find((metier) => metier.code === selectedStudent?.target_metier)
  const completedFormations = formations.filter((formation) =>
    selectedStudent?.completed_formations.includes(formation.code)
  )

  const afterChange = (message: string) => {
    setEditing(undefined); setDeleting(null); setDirty(true); setToast(message)
    window.setTimeout(() => setToast(''), 4000)
    setReloadKey((key) => key + 1)
  }

  const confirmDelete = async () => {
    if (!deleting) return
    setDeleteBusy(true)
    try {
      await api.delete(`/etudiants/${deleting.id}`)
      if (selectedId === deleting.id) setSelectedId('')
      afterChange('Étudiant supprimé.')
    } catch {
      setToast('Suppression impossible, réessayez.')
      window.setTimeout(() => setToast(''), 4000)
    } finally { setDeleteBusy(false) }
  }

  const totalGap = gaps.reduce((sum, gap) => sum + gap.niveau_manquant, 0)
  const graphNodeCount = recommendations.reduce(
    (sum, recommendation) => sum + (recommendation.chemin?.nodes.length ?? 0), 0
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
            {loading ? 'SYNCING DATA' : `${students.length.toLocaleString()} ACTIVE LEARNERS`}
          </div>
          <AddButton label="Ajouter un étudiant" onClick={() => setEditing(null)} />
        </div>
      </div>
      {dirty && <SyncNotice />}

      {error ? (
        <div className="universe-state">Unable to load the student universe. Check the API connection.</div>
      ) : loading ? (
        <div className="universe-state">Synchronizing learner data...</div>
      ) : (
        <div className="universe-layout">
          <aside className="student-explorer">
            <div className="explorer-title">
              <span>LEARNER DIRECTORY</span>
              <span>{filteredStudents.length.toString().padStart(3, '0')}</span>
            </div>

            <div className="student-search">
              <Search size={15} />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Find a learner..."
              />
            </div>

            <div className="student-list">
              {filteredStudents.slice(0, 80).map((student) => (
                <div className="student-item-row" key={student.id}>
                  <button
                    className={`student-item ${selectedId === student.id ? 'selected' : ''}`}
                    onClick={() => setSelectedId(student.id)}
                  >
                    <span className="student-avatar">{student.name.charAt(0).toUpperCase()}</span>
                    <span className="student-item-copy">
                      <strong>{student.name}</strong>
                      <small>{student.target_metier || 'Career not defined'}</small>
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
            <div className="directory-note">SHOWING UP TO 80 PROFILES</div>
          </aside>

          {selectedStudent && (
            <div className="student-profile">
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
                  <h3>{selectedStudent.name}</h3>
                  <p>{selectedStudent.email}</p>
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
                    <small>{selectedStudent.current_skills.length} DETECTED</small>
                  </div>
                  {selectedStudent.current_skills.length ? (
                    selectedStudent.current_skills.map((skill) => (
                      <div className="skill-row" key={skill.name}>
                        <div className="skill-info">
                          <span>{skill.name}</span>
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
                          <strong>{formation.title}</strong>
                          <small>{formation.code} · {formation.duration} HOURS</small>
                        </div>
                      </div>
                    ))
                  ) : (
                    <p className="panel-empty">No completed formations recorded.</p>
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

                      {gaps.length ? (
                        <div className="gap-list">
                          {gaps.map((gap) => (
                            <div className="gap-item" key={gap.competence}>
                              <div className="gap-info">
                                <strong>{gap.competence}</strong>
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
                        <p className="panel-empty">No skill gaps detected for this learner.</p>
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
                              <h5>{recommendation.formation?.title}</h5>
                              <p>{recommendation.formation?.description}</p>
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
                                <span>{recommendation.explication}</span>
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
                        <p className="panel-empty">No recommendations available for this learner.</p>
                      )}
                    </div>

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
                                    <strong>{formation.title}</strong>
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
                        <p className="panel-empty">No learning path available.</p>
                      )}
                    </div>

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
      <Toast message={toast} />
    </section>
  )
}
