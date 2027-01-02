import { useEffect, useState } from 'react'
import {
  Activity, ArrowUpRight, BriefcaseBusiness, GraduationCap, RefreshCw, Search, Sparkles,
} from 'lucide-react'
import { api, apiEndpoints } from '../services/api'
import { syncStateFrom, type SyncState } from '../services/sync'
import {
  AddButton, CompetenceForm, ConfirmDelete, FormationForm, ItemActions, MetierForm,
  serverError, SyncNotice, Toast,
  type CompetenceItem, type FormationItem, type MetierItem,
} from './Crud'

type RecordItem = {
  id?: string
  _id?: string
  nom?: string
  name?: string
  titre?: string
  title?: string
  description?: string
  domaine?: string
  [key: string]: unknown
}

function getArray(data: unknown): RecordItem[] {
  if (Array.isArray(data)) return data as RecordItem[]
  if (data && typeof data === 'object') {
    const value = data as Record<string, unknown>
    for (const key of ['data', 'items', 'results', 'formations', 'metiers', 'etudiants']) {
      if (Array.isArray(value[key])) return value[key] as RecordItem[]
    }
  }
  return []
}

const getName = (item: RecordItem) =>
  item.nom || item.name || item.titre || item.title || 'Untitled'

export default function CataloguePage({ type }: { type: 'formations' | 'careers' | 'competences' }) {
  const [items, setItems] = useState<RecordItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<RecordItem | null | undefined>(undefined)
  const [deleting, setDeleting] = useState<RecordItem | null>(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [toast, setToast] = useState('')
  const [toastWarning, setToastWarning] = useState(false)
  const [sync, setSync] = useState<SyncState | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const isFormations = type === 'formations'
  const isCompetences = type === 'competences'
  const title = isFormations ? 'Formation catalogue.'
    : isCompetences ? 'Skill catalogue.' : 'Career landscape.'
  const endpoint = isFormations ? apiEndpoints.formations
    : isCompetences ? apiEndpoints.competences : apiEndpoints.metiers

  useEffect(() => {
    let active = true
    setLoading(true)
    api.get(endpoint)
      .then((response) => {
        if (!active) return
        setItems(getArray(response.data))
        setError(false)
      })
      .catch(() => { if (active) setError(true) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [endpoint, reloadKey])

  const showToast = (message: string, warning = false) => {
    setToast(message)
    setToastWarning(warning)
    window.setTimeout(() => setToast(''), warning ? 8000 : 4000)
  }

  const afterChange = (message: string, syncState?: SyncState) => {
    setEditing(undefined)
    setDeleting(null)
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
      const response = await api.delete(`${endpoint}/${deleting.id}`)
      afterChange(
        isFormations ? 'Formation supprimée.'
          : isCompetences ? 'Compétence supprimée.' : 'Métier supprimé.',
        syncStateFrom(response.data),
      )
    } catch (err) {
      showToast(serverError(err), true)
    } finally { setDeleteBusy(false) }
  }

  const filtered = items.filter((item) => {
    const term = query.trim().toLowerCase()
    if (!term) return true
    // Chercher aussi par code, description et compétences : « PY101 »
    // ou « Python » ne trouvaient rien avec le seul titre.
    const skills = [
      ...((item.skills_taught as string[] | undefined) ?? []),
      ...(((item.required_skills as { name: string }[] | undefined) ?? [])
        .map((skill) => skill.name)),
      ...((item.tags as string[] | undefined) ?? []),
    ]
    return [getName(item), item.code, item.description, item.level, item.domain, item.domaine, ...skills]
      .some((value) => String(value ?? '').toLowerCase().includes(term))
  })

  // Compétences regroupées par domaine, dans l'ordre d'apparition du catalogue.
  const groups: Array<{ domain: string; items: RecordItem[] }> = []
  if (isCompetences) {
    for (const item of filtered) {
      const domain = String(item.domain ?? item.domaine ?? 'Other')
      const group = groups.find((entry) => entry.domain === domain)
      if (group) group.items.push(item)
      else groups.push({ domain, items: [item] })
    }
  }

  useEffect(() => {
    const refresh = () => setReloadKey((key) => key + 1)
    window.addEventListener('focus', refresh)
    return () => window.removeEventListener('focus', refresh)
  }, [])

  const renderCard = (item: RecordItem, index: number) => (
    <article className="catalogue-card" key={String(item._id || item.id || index)}>
      <div className="catalogue-card-top">
        <span className="catalogue-card-icon">
          {isFormations ? <GraduationCap size={20} />
            : isCompetences ? <Sparkles size={20} /> : <BriefcaseBusiness size={20} />}
        </span>
        <span className="catalogue-number">#{String(index + 1).padStart(2, '0')}</span>
        <ItemActions name={getName(item)}
          onEdit={() => setEditing(item)} onDelete={() => setDeleting(item)} />
      </div>
      <h3 className="bidi-isolate">{getName(item)}</h3>
      <p className="bidi-isolate">{item.description || item.domaine || 'Part of the SkillPath learning ecosystem.'}</p>
      <div className="catalogue-card-bottom">
        <span>{isFormations ? 'LEARNING RESOURCE' : isCompetences ? 'COMPETENCY' : 'CAREER TARGET'}</span>
        <ArrowUpRight size={17} />
      </div>
    </article>
  )

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <span className="page-eyebrow">
            {isFormations ? 'LEARNING RESOURCES' : isCompetences ? 'COMPETENCY CATALOGUE' : 'PROFESSIONAL LANDSCAPE'}
          </span>
          <h1>{title}</h1>
          <p>
            {isFormations
              ? 'Browse the learning resources available in your educational ecosystem.'
              : isCompetences
                ? 'The competencies learners build, formations teach and careers require, grouped by domain.'
                : 'Explore the professional destinations connected to the learning ecosystem.'}
          </p>
        </div>
        <div className="page-heading-actions">
          <AddButton
            label={isFormations ? 'Ajouter une formation' : isCompetences ? 'Ajouter une compétence' : 'Ajouter un métier'}
            onClick={() => setEditing(null)}
          />
        </div>
      </div>
      {sync && <SyncNotice sync={sync} />}
      <div className="catalogue-toolbar">
        <div className="catalogue-search">
          <Search size={17} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={isFormations ? 'Search formations...' : isCompetences ? 'Search skills...' : 'Search career targets...'}
          />
        </div>
        <span className="catalogue-count">
          {loading ? 'Loading...' : `${filtered.length} ${filtered.length === 1 ? 'record' : 'records'}`}
        </span>
      </div>

      {loading ? (
        <div className="page-loading">
          <span className="loading-spinner" />
          <span>Loading catalogue...</span>
        </div>
      ) : error ? (
        <div className="empty-state">
          <Activity size={25} />
          <h3>Could not load data</h3>
          <p>Check the backend connection and try again.</p>
          <button type="button" className="graph-retry"
            onClick={() => setReloadKey((key) => key + 1)}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <Search size={25} />
          <h3>No matching records</h3>
          <p>Try another search term.</p>
        </div>
      ) : isCompetences ? (
        groups.map((group) => (
          <section className="competence-domain-group" key={group.domain}>
            <div className="competence-domain-heading">
              <h2 className="bidi-isolate">{group.domain}</h2>
              <span>{group.items.length} {group.items.length === 1 ? 'skill' : 'skills'}</span>
            </div>
            <div className="catalogue-grid">
              {group.items.map((item, index) => renderCard(item, index))}
            </div>
          </section>
        ))
      ) : (
        <div className="catalogue-grid">
          {filtered.map((item, index) => renderCard(item, index))}
        </div>
      )}
      {editing !== undefined && (isFormations ? (
        <FormationForm item={editing as FormationItem | null}
          onClose={() => setEditing(undefined)} onSaved={afterChange} />
      ) : isCompetences ? (
        <CompetenceForm item={editing as CompetenceItem | null}
          onClose={() => setEditing(undefined)} onSaved={afterChange} />
      ) : (
        <MetierForm item={editing as MetierItem | null}
          onClose={() => setEditing(undefined)} onSaved={afterChange} />
      ))}
      {deleting && (
        <ConfirmDelete name={getName(deleting)}
          kind={isFormations ? 'la formation' : isCompetences ? 'la compétence' : 'le métier'} busy={deleteBusy}
          onCancel={() => setDeleting(null)} onConfirm={confirmDelete} />
      )}
      <Toast message={toast} warning={toastWarning} />
    </div>
  )
}
