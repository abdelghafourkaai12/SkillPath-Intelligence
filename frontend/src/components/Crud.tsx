import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, Check, CheckCircle2, ChevronDown, Pencil, Plus, Search, Trash2, X } from 'lucide-react'
import { api } from '../services/api'
import { syncStateFrom, type SyncState } from '../services/sync'


export type Skill = { name: string; level: number }
export type FormationItem = {
  id: string; code: string; title: string; description: string; level: string
  duration: number; skills_taught: string[]; prerequisites: string[]; tags?: string[]
}
export type MetierItem = {
  id: string; code: string; title: string; description: string; required_skills: Skill[]
}
export type StudentItem = {
  id: string; name: string; email: string; current_skills: Skill[]
  completed_formations: string[]; target_metier: string; statut?: string; graph_enabled?: boolean
}

export function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button type="button" className="crud-add-button" onClick={onClick}>
      <Plus size={16} /> {label}
    </button>
  )
}

export function ItemActions({ name, onEdit, onDelete }: {
  name: string; onEdit: () => void; onDelete: () => void
}) {
  return (
    <span className="crud-item-actions">
      <button type="button" className="crud-icon-button" onClick={onEdit}
        aria-label={`Modifier ${name}`} title="Modifier"><Pencil size={14} /></button>
      <button type="button" className="crud-icon-button crud-icon-danger" onClick={onDelete}
        aria-label={`Supprimer ${name}`} title="Supprimer"><Trash2 size={14} /></button>
    </span>
  )
}

export function SyncNotice({ sync }: { sync?: SyncState | null }) {
  if (sync?.status === 'failed') {
    return (
      <div className="crud-sync-notice crud-sync-failed" role="alert">
        <AlertTriangle size={16} />
        <span>
          Enregistré dans MongoDB, mais la synchronisation Neo4j n’a pas abouti
          {sync.warning ? ` : ${sync.warning}` : ''}. Le graphe et les
          recommandations peuvent ne pas encore refléter ce changement.
        </span>
      </div>
    )
  }
  if (sync?.status === 'ok') {
    return (
      <div className="crud-sync-notice" role="status">
        <CheckCircle2 size={16} />
        <span>
          Enregistré dans MongoDB et synchronisé dans Neo4j : le graphe et les
          recommandations reflètent déjà ce changement.
        </span>
      </div>
    )
  }
  return (
    <div className="crud-sync-notice" role="status">
      <AlertTriangle size={16} />
      <span>
        Enregistré dans MongoDB. La synchronisation Neo4j est automatique ;
        tout échec sera signalé ici plutôt qu’annoncé comme un succès.
      </span>
    </div>
  )
}

export function Toast({ message, warning = false }: { message: string; warning?: boolean }) {
  if (!message) return null
  return (
    <div className={`crud-toast ${warning ? 'crud-toast-warning' : ''}`}
      role={warning ? 'alert' : 'status'}>
      {warning ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} />} {message}
    </div>
  )
}

function Modal({ title, onClose, children }: {
  title: string; onClose: () => void; children: ReactNode
}) {
  const modalRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    modalRef.current?.focus()
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])
  // Portal: un ancêtre transformé rendrait le positionnement fixe relatif à la page.
  return createPortal(
    <div className="crud-overlay" onClick={onClose}>
      <div className="crud-modal" role="dialog" aria-modal="true" aria-label={title}
        ref={modalRef} tabIndex={-1}
        onClick={(event) => event.stopPropagation()}>
        <div className="crud-modal-heading">
          <h3>{title}</h3>
          <button type="button" className="crud-icon-button" onClick={onClose}
            aria-label="Fermer"><X size={16} /></button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  )
}

export function ConfirmDelete({ name, kind, busy, onCancel, onConfirm }: {
  name: string; kind: string; busy: boolean
  onCancel: () => void; onConfirm: () => void
}) {
  return (
    <Modal title={`Supprimer ${kind}`} onClose={onCancel}>
      <p className="crud-confirm-text">
        Supprimer définitivement <strong className="bidi-isolate">{name}</strong> ? Cette action est irréversible.
      </p>
      <div className="crud-form-actions">
        <button type="button" className="crud-cancel-button" onClick={onCancel} disabled={busy}>
          Annuler
        </button>
        <button type="button" className="crud-delete-button" onClick={onConfirm} disabled={busy}>
          {busy ? 'Suppression...' : 'Supprimer'}
        </button>
      </div>
    </Modal>
  )
}

function Field({ label, error, children }: {
  label: string; error?: string; children: ReactNode
}) {
  return (
    <div className="crud-field">
      <span>{label}</span>
      {children}
      {error && <small className="crud-field-error">{error}</small>}
    </div>
  )
}

export function serverError(error: unknown): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length) {
    return detail.map((item: { msg?: string }) => item.msg ?? '').filter(Boolean).join(' · ')
      || 'Données invalides, vérifiez les champs.'
  }
  return 'Le serveur n’a pas répondu. Vérifiez la connexion puis réessayez.'
}

const csv = (value: string) => value.split(',').map((item) => item.trim()).filter(Boolean)

function parseSkills(value: string): { skills: Skill[]; error?: string } {
  const skills: Skill[] = []
  for (const line of value.split('\n').map((item) => item.trim()).filter(Boolean)) {
    const match = line.match(/^(.+?)\s*[:=]\s*([1-5])$/)
    if (!match) return { skills, error: `Format attendu « Compétence : niveau (1 à 5) », ligne : ${line}` }
    skills.push({ name: match[1].trim(), level: Number(match[2]) })
  }
  return { skills }
}

const skillsText = (skills: Skill[] = []) =>
  skills.map((skill) => `${skill.name} : ${skill.level}`).join('\n')


// Catalogue de référence pour le contrôle des saisies : une compétence ou
// un code hors catalogue est refusé ici avant même l'appel serveur, avec
// le même message explicite que l'API.
function useCatalogue() {
  const [skills, setSkills] = useState<string[]>([])
  const [codes, setCodes] = useState<string[]>([])
  useEffect(() => {
    let active = true
    Promise.all([
      api.get('/competences').catch(() => ({ data: [] })),
      api.get('/formations').catch(() => ({ data: [] })),
    ]).then(([skillRes, formationRes]) => {
      if (!active) return
      setSkills((skillRes.data as Array<{ name: string }>).map((item) => item.name))
      setCodes((formationRes.data as Array<{ code: string }>).map((item) => item.code))
    })
    return () => { active = false }
  }, [])
  return { skills, codes }
}

function unknownValues(values: string[], known: string[]): string[] {
  if (!known.length) return []
  return values.filter((value) => !known.includes(value))
}

type FormProps<T> = {
  item: T | null
  onClose: () => void
  onSaved: (message: string, sync?: SyncState) => void
}

function FormShell({ title, error, busy, submitLabel, onClose, onSubmit, children }: {
  title: string; error: string; busy: boolean; submitLabel: string
  onClose: () => void; onSubmit: (event: FormEvent) => void; children: ReactNode
}) {
  return (
    <Modal title={title} onClose={onClose}>
      <form className="crud-form" onSubmit={onSubmit} noValidate>
        {children}
        {error && <div className="crud-form-error" role="alert">{error}</div>}
        <div className="crud-form-actions">
          <button type="button" className="crud-cancel-button" onClick={onClose} disabled={busy}>
            Annuler
          </button>
          <button type="submit" className="crud-submit-button" disabled={busy}>
            {busy ? 'Enregistrement...' : submitLabel}
          </button>
        </div>
      </form>
    </Modal>
  )
}


const normalizeText = (value: string) =>
  value.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

/** Liste déroulante avec recherche immédiate et état vide explicite. */
function SearchableSelect({ value, options, onChange, placeholder, label }: {
  value: string
  options: Array<{ value: string; label: string }>
  onChange: (value: string) => void
  placeholder: string
  label: string
}) {
  const [query, setQuery] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const selected = options.find((option) => option.value === value)
  const term = normalizeText((query ?? '').trim())
  const matches = term
    ? options.filter((option) => normalizeText(option.label).includes(term))
    : options
  return (
    <div className="crud-picker">
      <Search size={14} aria-hidden />
      <input
        role="combobox" aria-label={label} aria-expanded={open} aria-autocomplete="list"
        value={query ?? selected?.label ?? ''}
        placeholder={placeholder}
        onFocus={(event) => { setQuery(''); setOpen(true); event.target.select() }}
        onChange={(event) => { setQuery(event.target.value); setOpen(true) }}
        onKeyDown={(event) => {
          if (event.key === 'Escape') { setQuery(null); setOpen(false) }
          if (event.key === 'Enter' && open && matches[0]) {
            event.preventDefault(); onChange(matches[0].value); setQuery(null); setOpen(false)
          }
        }}
        onBlur={() => window.setTimeout(() => { setOpen(false); setQuery(null) }, 120)}
      />
      <ChevronDown size={14} aria-hidden />
      {open && (
        <div className="crud-picker-menu" role="listbox">
          {matches.slice(0, 30).map((option) => (
            <button type="button" role="option" key={option.value}
              aria-selected={option.value === value}
              className={option.value === value ? 'selected' : ''}
              onMouseDown={(event) => {
                event.preventDefault(); onChange(option.value); setQuery(null); setOpen(false)
              }}>
              {option.label}
              {option.value === value && <Check size={13} />}
            </button>
          ))}
          {matches.length === 0 && (
            <p className="crud-picker-empty">Aucun résultat pour « {query} ».</p>
          )}
          {matches.length > 30 && (
            <p className="crud-picker-empty">
              {matches.length} résultats — continuez à taper pour filtrer.
            </p>
          )}
        </div>
      )}
    </div>
  )
}

/** Choix multiple cherchable (compétences, prérequis, formations terminées). */
function MultiPicker({ value, options, onChange, placeholder, label }: {
  value: string
  options: string[]
  onChange: (value: string) => void
  placeholder: string
  label: string
}) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const selected = csv(value)
  const term = normalizeText(query.trim())
  const matches = options.filter((option) => !term || normalizeText(option).includes(term))
  const toggle = (option: string) => {
    const next = selected.includes(option)
      ? selected.filter((item) => item !== option)
      : [...selected, option]
    onChange(next.join(', '))
  }
  return (
    <div className="crud-multi-picker">
      {selected.length > 0 && (
        <div className="crud-chip-row">
          {selected.map((item) => (
            <button type="button" key={item} className="crud-chip"
              aria-label={`Retirer ${item}`} onClick={() => toggle(item)}>
              {item} <X size={12} />
            </button>
          ))}
        </div>
      )}
      <div className="crud-picker">
        <Search size={14} aria-hidden />
        <input
          aria-label={label} value={query} placeholder={placeholder}
          onFocus={() => setOpen(true)}
          onChange={(event) => { setQuery(event.target.value); setOpen(true) }}
          onKeyDown={(event) => { if (event.key === 'Escape') setOpen(false) }}
          onBlur={() => window.setTimeout(() => setOpen(false), 120)}
        />
        <ChevronDown size={14} aria-hidden />
        {open && (
          <div className="crud-picker-menu" role="listbox" aria-multiselectable="true">
            {matches.slice(0, 30).map((option) => (
              <button type="button" role="option" key={option}
                aria-selected={selected.includes(option)}
                className={selected.includes(option) ? 'selected' : ''}
                onMouseDown={(event) => { event.preventDefault(); toggle(option) }}>
                {option}
                {selected.includes(option) && <Check size={13} />}
              </button>
            ))}
            {matches.length === 0 && (
              <p className="crud-picker-empty">
                {options.length === 0
                  ? 'Catalogue en cours de chargement ou vide.'
                  : `Aucun résultat pour « ${query} ».`}
              </p>
            )}
            {matches.length > 30 && (
              <p className="crud-picker-empty">
                {matches.length} résultats — continuez à taper pour filtrer.
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

/** Ajout d'une compétence du catalogue avec niveau, sans taper le format. */
function SkillLevelPicker({ catalogueSkills, value, onChange }: {
  catalogueSkills: string[]
  value: string
  onChange: (value: string) => void
}) {
  const [query, setQuery] = useState('')
  const [level, setLevel] = useState('3')
  const [open, setOpen] = useState(false)
  const term = normalizeText(query.trim())
  const matches = catalogueSkills.filter(
    (skill) => !term || normalizeText(skill).includes(term))
  const add = (skill: string) => {
    const lines = value.split('\n').map((line) => line.trim()).filter(Boolean)
      .filter((line) => normalizeText(line.split(/[:=]/)[0].trim()) !== normalizeText(skill))
    onChange([...lines, `${skill} : ${level}`].join('\n'))
    setQuery('')
    setOpen(false)
  }
  return (
    <div className="crud-skill-adder">
      <div className="crud-picker">
        <Search size={14} aria-hidden />
        <input
          aria-label="Rechercher une compétence du catalogue" value={query}
          placeholder="Rechercher une compétence…"
          onFocus={() => setOpen(true)}
          onChange={(event) => { setQuery(event.target.value); setOpen(true) }}
          onKeyDown={(event) => {
            if (event.key === 'Escape') setOpen(false)
            if (event.key === 'Enter' && open && matches[0]) {
              event.preventDefault(); add(matches[0])
            }
          }}
          onBlur={() => window.setTimeout(() => setOpen(false), 120)}
        />
        <ChevronDown size={14} aria-hidden />
        {open && (
          <div className="crud-picker-menu" role="listbox">
            {matches.slice(0, 30).map((skill) => (
              <button type="button" role="option" aria-selected="false" key={skill}
                onMouseDown={(event) => { event.preventDefault(); add(skill) }}>
                {skill} <span>→ niveau {level}</span>
              </button>
            ))}
            {matches.length === 0 && (
              <p className="crud-picker-empty">
                {catalogueSkills.length === 0
                  ? 'Catalogue en cours de chargement ou vide.'
                  : `Aucune compétence du catalogue pour « ${query} ».`}
              </p>
            )}
          </div>
        )}
      </div>
      <select aria-label="Niveau de la compétence ajoutée" value={level}
        onChange={(event) => setLevel(event.target.value)}>
        {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>Niveau {n}</option>)}
      </select>
    </div>
  )
}

export function FormationForm({ item, onClose, onSaved }: FormProps<FormationItem>) {
  const catalogue = useCatalogue()
  const [form, setForm] = useState({
    code: item?.code ?? '', title: item?.title ?? '', description: item?.description ?? '',
    level: item?.level ?? 'Débutant', duration: String(item?.duration ?? ''),
    skills: (item?.skills_taught ?? []).join(', '),
    prerequisites: (item?.prerequisites ?? []).join(', '),
    tags: (item?.tags ?? []).join(', '),
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [key]: event.target.value })
  const setValue = (key: keyof typeof form) => (value: string) =>
    setForm((current) => ({ ...current, [key]: value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    const next: Record<string, string> = {}
    if (!form.code.trim()) next.code = 'Le code est obligatoire.'
    if (!form.title.trim()) next.title = 'Le titre est obligatoire.'
    if (!form.description.trim()) next.description = 'La description est obligatoire.'
    if (!Number.isInteger(Number(form.duration)) || Number(form.duration) <= 0)
      next.duration = 'Durée en heures, nombre entier supérieur à 0.'
    if (!csv(form.skills).length) next.skills = 'Au moins une compétence enseignée.'
    const badSkills = unknownValues(csv(form.skills), catalogue.skills)
    if (badSkills.length)
      next.skills = `Compétences hors catalogue : ${badSkills.join(', ')}. Choisissez des compétences du catalogue (page Skills).`
    const badPrereq = unknownValues(
      csv(form.prerequisites), [...catalogue.codes, ...catalogue.skills])
    if (badPrereq.length)
      next.prerequisites = `Prérequis inconnus : ${badPrereq.join(', ')}. Un prérequis est un code de formation ou une compétence du catalogue.`
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      code: form.code.trim(), title: form.title.trim(), description: form.description.trim(),
      level: form.level, duration: Number(form.duration), skills_taught: csv(form.skills),
      prerequisites: csv(form.prerequisites), tags: csv(form.tags),
    }
    try {
      const response = item
        ? await api.put(`/formations/${item.id}`, payload)
        : await api.post('/formations', payload)
      onSaved(item ? 'Formation modifiée.' : 'Formation ajoutée.', syncStateFrom(response.data))
    } catch (err) { setError(serverError(err)) } finally { setBusy(false) }
  }

  return (
    <FormShell title={item ? 'Modifier la formation' : 'Ajouter une formation'} error={error}
      busy={busy} submitLabel={item ? 'Enregistrer' : 'Ajouter'} onClose={onClose} onSubmit={submit}>
      <div className="crud-form-grid">
        <Field label="Code *" error={errors.code}>
          <input value={form.code} onChange={set('code')} placeholder="PY101" /></Field>
        <Field label="Niveau *">
          <SearchableSelect label="Niveau" value={form.level} onChange={setValue('level')}
            placeholder="Rechercher un niveau…"
            options={['Débutant', 'Intermédiaire', 'Avancé']
              .map((level) => ({ value: level, label: level }))} />
        </Field>
      </div>
      <Field label="Titre *" error={errors.title}>
        <input value={form.title} onChange={set('title')} placeholder="Python pour débuter" /></Field>
      <Field label="Description *" error={errors.description}>
        <textarea rows={3} value={form.description} onChange={set('description')} /></Field>
      <Field label="Durée (heures) *" error={errors.duration}>
        <input type="number" min="1" value={form.duration} onChange={set('duration')} /></Field>
      <Field label="Compétences enseignées *" error={errors.skills}>
        <MultiPicker label="Compétences enseignées" value={form.skills}
          options={catalogue.skills} onChange={setValue('skills')}
          placeholder="Rechercher une compétence du catalogue…" />
      </Field>
      <Field label="Prérequis (codes de formations ou compétences)" error={errors.prerequisites}>
        <MultiPicker label="Prérequis" value={form.prerequisites}
          options={[...new Set([...catalogue.codes, ...catalogue.skills])]}
          onChange={setValue('prerequisites')}
          placeholder="Rechercher un code (PY101) ou une compétence…" />
      </Field>
      <Field label="Étiquettes (séparées par des virgules)">
        <input value={form.tags} onChange={set('tags')} /></Field>
    </FormShell>
  )
}

export function MetierForm({ item, onClose, onSaved }: FormProps<MetierItem>) {
  const catalogue = useCatalogue()
  const [form, setForm] = useState({
    code: item?.code ?? '', title: item?.title ?? '', description: item?.description ?? '',
    skills: skillsText(item?.required_skills),
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [key]: event.target.value })
  const setValue = (key: keyof typeof form) => (value: string) =>
    setForm((current) => ({ ...current, [key]: value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    const parsed = parseSkills(form.skills)
    const next: Record<string, string> = {}
    if (!form.code.trim()) next.code = 'Le code est obligatoire.'
    if (!form.title.trim()) next.title = 'Le titre est obligatoire.'
    if (!form.description.trim()) next.description = 'La description est obligatoire.'
    if (parsed.error) next.skills = parsed.error
    else if (!parsed.skills.length) next.skills = 'Au moins une compétence requise.'
    else {
      const bad = unknownValues(parsed.skills.map((skill) => skill.name), catalogue.skills)
      if (bad.length)
        next.skills = `Compétences hors catalogue : ${bad.join(', ')}. Choisissez des compétences du catalogue (page Skills).`
    }
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      code: form.code.trim(), title: form.title.trim(),
      description: form.description.trim(), required_skills: parsed.skills,
    }
    try {
      const response = item
        ? await api.put(`/metiers/${item.id}`, payload)
        : await api.post('/metiers', payload)
      onSaved(item ? 'Métier modifié.' : 'Métier ajouté.', syncStateFrom(response.data))
    } catch (err) { setError(serverError(err)) } finally { setBusy(false) }
  }

  return (
    <FormShell title={item ? 'Modifier le métier' : 'Ajouter un métier'} error={error}
      busy={busy} submitLabel={item ? 'Enregistrer' : 'Ajouter'} onClose={onClose} onSubmit={submit}>
      <Field label="Code *" error={errors.code}>
        <input value={form.code} onChange={set('code')} placeholder="DATA_SCI" /></Field>
      <Field label="Titre *" error={errors.title}>
        <input value={form.title} onChange={set('title')} placeholder="Data Scientist" /></Field>
      <Field label="Description *" error={errors.description}>
        <textarea rows={3} value={form.description} onChange={set('description')} /></Field>
      <Field label="Compétences requises *"
        error={errors.skills}>
        <SkillLevelPicker catalogueSkills={catalogue.skills} value={form.skills}
          onChange={setValue('skills')} />
        <textarea rows={4} value={form.skills} onChange={set('skills')}
          aria-label="Compétences requises, une par ligne : Compétence : niveau"
          placeholder={'Python : 3\nSQL : 3'} />
      </Field>
    </FormShell>
  )
}

export function StudentForm({ item, metiers, onClose, onSaved }:
  FormProps<StudentItem> & { metiers: MetierItem[] }) {
  const catalogue = useCatalogue()
  const [form, setForm] = useState({
    name: item?.name ?? '', email: item?.email ?? '',
    target: item?.target_metier ?? metiers[0]?.code ?? '',
    skills: skillsText(item?.current_skills),
    completed: (item?.completed_formations ?? []).join(', '),
    statut: item?.statut ?? 'actif',
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [key]: event.target.value })
  const setValue = (key: keyof typeof form) => (value: string) =>
    setForm((current) => ({ ...current, [key]: value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    const parsed = parseSkills(form.skills)
    const next: Record<string, string> = {}
    if (!form.name.trim()) next.name = 'Le nom est obligatoire.'
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim()))
      next.email = 'Adresse e-mail invalide.'
    if (!form.target) next.target = 'Choisissez un métier cible.'
    if (parsed.error) next.skills = parsed.error
    else {
      const bad = unknownValues(parsed.skills.map((skill) => skill.name), catalogue.skills)
      if (bad.length)
        next.skills = `Compétences hors catalogue : ${bad.join(', ')}. Choisissez des compétences du catalogue (page Skills).`
    }
    const badCodes = unknownValues(csv(form.completed), catalogue.codes)
    if (badCodes.length)
      next.completed = `Formations terminées inconnues : ${badCodes.join(', ')}. Utilisez les codes du catalogue (ex. PY101, SQL101).`
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      name: form.name.trim(), email: form.email.trim(), current_skills: parsed.skills,
      completed_formations: csv(form.completed), target_metier: form.target,
      statut: form.statut, graph_enabled: form.statut === 'actif',
    }
    try {
      const response = item
        ? await api.put(`/etudiants/${item.id}`, payload)
        : await api.post('/etudiants', payload)
      onSaved(item ? 'Étudiant modifié.' : 'Étudiant ajouté.', syncStateFrom(response.data))
    } catch (err) { setError(serverError(err)) } finally { setBusy(false) }
  }

  return (
    <FormShell title={item ? 'Modifier l’étudiant' : 'Ajouter un étudiant'} error={error}
      busy={busy} submitLabel={item ? 'Enregistrer' : 'Ajouter'} onClose={onClose} onSubmit={submit}>
      <Field label="Nom *" error={errors.name}>
        <input value={form.name} onChange={set('name')} placeholder="Camille Martin" /></Field>
      <Field label="E-mail *" error={errors.email}>
        <input type="email" value={form.email} onChange={set('email')}
          placeholder="camille@exemple.fr" /></Field>
      <div className="crud-form-grid">
        <Field label="Métier cible *" error={errors.target}>
          <SearchableSelect label="Métier cible" value={form.target}
            onChange={setValue('target')} placeholder="Rechercher un métier…"
            options={metiers.map((metier) => ({ value: metier.code, label: metier.title }))} />
        </Field>
        <Field label="Statut">
          <SearchableSelect label="Statut" value={form.statut}
            onChange={setValue('statut')} placeholder="Rechercher un statut…"
            options={[
              { value: 'actif', label: 'Actif (dans le graphe)' },
              { value: 'archive', label: 'Archivé (hors graphe)' },
            ]} />
        </Field>
      </div>
      <Field label="Compétences actuelles"
        error={errors.skills}>
        <SkillLevelPicker catalogueSkills={catalogue.skills} value={form.skills}
          onChange={setValue('skills')} />
        <textarea rows={4} value={form.skills} onChange={set('skills')}
          aria-label="Compétences actuelles, une par ligne : Compétence : niveau"
          placeholder={'Python : 2\nSQL : 1'} />
      </Field>
      <Field label="Formations terminées" error={errors.completed}>
        <MultiPicker label="Formations terminées" value={form.completed}
          options={catalogue.codes} onChange={setValue('completed')}
          placeholder="Rechercher un code de formation (PY101)…" />
      </Field>
    </FormShell>
  )
}

export type CompetenceItem = {
  id: string; name: string; domain: string; description: string
}

export const COMPETENCE_DOMAINS = [
  'Data & IA', 'Développement', 'Cloud & DevOps',
  'Bases de données', 'Cybersécurité',
]

export function CompetenceForm({ item, onClose, onSaved }: FormProps<CompetenceItem>) {
  const [form, setForm] = useState({
    name: item?.name ?? '', domain: item?.domain ?? COMPETENCE_DOMAINS[0],
    description: item?.description ?? '',
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [key]: event.target.value })
  const setValue = (key: keyof typeof form) => (value: string) =>
    setForm((current) => ({ ...current, [key]: value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    const next: Record<string, string> = {}
    if (!form.name.trim()) next.name = 'Le nom de la compétence est obligatoire.'
    if (!COMPETENCE_DOMAINS.includes(form.domain)) next.domain = 'Choisissez un domaine.'
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      name: form.name.trim(), domain: form.domain,
      description: form.description.trim(),
    }
    try {
      const response = item
        ? await api.put(`/competences/${item.id}`, payload)
        : await api.post('/competences', payload)
      onSaved(item ? 'Compétence modifiée.' : 'Compétence ajoutée.', syncStateFrom(response.data))
    } catch (err) { setError(serverError(err)) } finally { setBusy(false) }
  }

  return (
    <FormShell title={item ? 'Modifier la compétence' : 'Ajouter une compétence'}
      error={error} busy={busy} submitLabel={item ? 'Enregistrer' : 'Ajouter'}
      onClose={onClose} onSubmit={submit}>
      <Field label="Nom *" error={errors.name}>
        <input value={form.name} onChange={set('name')} placeholder="Python" /></Field>
      <Field label="Domaine *" error={errors.domain}>
        <SearchableSelect label="Domaine" value={form.domain}
          onChange={setValue('domain')} placeholder="Rechercher un domaine…"
          options={COMPETENCE_DOMAINS.map((domain) => ({ value: domain, label: domain }))} />
      </Field>
      <Field label="Description">
        <textarea rows={3} value={form.description} onChange={set('description')} /></Field>
    </FormShell>
  )
}
