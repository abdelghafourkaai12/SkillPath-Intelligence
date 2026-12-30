import { useState, type FormEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, CheckCircle2, Pencil, Plus, Trash2, X } from 'lucide-react'
import { api } from '../services/api'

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

export function SyncNotice() {
  return (
    <div className="crud-sync-notice" role="status">
      <AlertTriangle size={16} />
      <span>
        Enregistré dans MongoDB. Les recommandations Neo4j seront à jour après la
        synchronisation : <code>python scripts/sync_neo4j.py</code>
      </span>
    </div>
  )
}

export function Toast({ message }: { message: string }) {
  if (!message) return null
  return <div className="crud-toast" role="status"><CheckCircle2 size={16} /> {message}</div>
}

function Modal({ title, onClose, children }: {
  title: string; onClose: () => void; children: ReactNode
}) {
  // Portal: un ancêtre transformé rendrait le positionnement fixe relatif à la page.
  return createPortal(
    <div className="crud-overlay" onClick={onClose}>
      <div className="crud-modal" role="dialog" aria-modal="true" aria-label={title}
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
        Supprimer définitivement <strong>{name}</strong> ? Cette action est irréversible.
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
    <label className="crud-field">
      <span>{label}</span>
      {children}
      {error && <small className="crud-field-error">{error}</small>}
    </label>
  )
}

function serverError(error: unknown): string {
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

type FormProps<T> = {
  item: T | null
  onClose: () => void
  onSaved: (message: string) => void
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

export function FormationForm({ item, onClose, onSaved }: FormProps<FormationItem>) {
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

  async function submit(event: FormEvent) {
    event.preventDefault()
    const next: Record<string, string> = {}
    if (!form.code.trim()) next.code = 'Le code est obligatoire.'
    if (!form.title.trim()) next.title = 'Le titre est obligatoire.'
    if (!form.description.trim()) next.description = 'La description est obligatoire.'
    if (!Number.isInteger(Number(form.duration)) || Number(form.duration) <= 0)
      next.duration = 'Durée en heures, nombre entier supérieur à 0.'
    if (!csv(form.skills).length) next.skills = 'Au moins une compétence enseignée.'
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      code: form.code.trim(), title: form.title.trim(), description: form.description.trim(),
      level: form.level, duration: Number(form.duration), skills_taught: csv(form.skills),
      prerequisites: csv(form.prerequisites), tags: csv(form.tags),
    }
    try {
      if (item) await api.put(`/formations/${item.id}`, payload)
      else await api.post('/formations', payload)
      onSaved(item ? 'Formation modifiée.' : 'Formation ajoutée.')
    } catch (err) { setError(serverError(err)) } finally { setBusy(false) }
  }

  return (
    <FormShell title={item ? 'Modifier la formation' : 'Ajouter une formation'} error={error}
      busy={busy} submitLabel={item ? 'Enregistrer' : 'Ajouter'} onClose={onClose} onSubmit={submit}>
      <div className="crud-form-grid">
        <Field label="Code *" error={errors.code}>
          <input value={form.code} onChange={set('code')} placeholder="PY101" /></Field>
        <Field label="Niveau *">
          <select value={form.level} onChange={set('level')}>
            <option>Débutant</option><option>Intermédiaire</option><option>Avancé</option>
          </select></Field>
      </div>
      <Field label="Titre *" error={errors.title}>
        <input value={form.title} onChange={set('title')} placeholder="Python pour débuter" /></Field>
      <Field label="Description *" error={errors.description}>
        <textarea rows={3} value={form.description} onChange={set('description')} /></Field>
      <Field label="Durée (heures) *" error={errors.duration}>
        <input type="number" min="1" value={form.duration} onChange={set('duration')} /></Field>
      <Field label="Compétences enseignées (séparées par des virgules) *" error={errors.skills}>
        <input value={form.skills} onChange={set('skills')} placeholder="Python, Git" /></Field>
      <Field label="Prérequis (codes ou compétences, séparés par des virgules)">
        <input value={form.prerequisites} onChange={set('prerequisites')} placeholder="PY101" /></Field>
      <Field label="Étiquettes (séparées par des virgules)">
        <input value={form.tags} onChange={set('tags')} /></Field>
    </FormShell>
  )
}

export function MetierForm({ item, onClose, onSaved }: FormProps<MetierItem>) {
  const [form, setForm] = useState({
    code: item?.code ?? '', title: item?.title ?? '', description: item?.description ?? '',
    skills: skillsText(item?.required_skills),
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm({ ...form, [key]: event.target.value })

  async function submit(event: FormEvent) {
    event.preventDefault()
    const parsed = parseSkills(form.skills)
    const next: Record<string, string> = {}
    if (!form.code.trim()) next.code = 'Le code est obligatoire.'
    if (!form.title.trim()) next.title = 'Le titre est obligatoire.'
    if (!form.description.trim()) next.description = 'La description est obligatoire.'
    if (parsed.error) next.skills = parsed.error
    else if (!parsed.skills.length) next.skills = 'Au moins une compétence requise.'
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      code: form.code.trim(), title: form.title.trim(),
      description: form.description.trim(), required_skills: parsed.skills,
    }
    try {
      if (item) await api.put(`/metiers/${item.id}`, payload)
      else await api.post('/metiers', payload)
      onSaved(item ? 'Métier modifié.' : 'Métier ajouté.')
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
      <Field label="Compétences requises, une par ligne : Compétence : niveau (1 à 5) *"
        error={errors.skills}>
        <textarea rows={5} value={form.skills} onChange={set('skills')}
          placeholder={'Python : 3\nSQL : 3'} /></Field>
    </FormShell>
  )
}

export function StudentForm({ item, metiers, onClose, onSaved }:
  FormProps<StudentItem> & { metiers: MetierItem[] }) {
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

  async function submit(event: FormEvent) {
    event.preventDefault()
    const parsed = parseSkills(form.skills)
    const next: Record<string, string> = {}
    if (!form.name.trim()) next.name = 'Le nom est obligatoire.'
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim()))
      next.email = 'Adresse e-mail invalide.'
    if (!form.target) next.target = 'Choisissez un métier cible.'
    if (parsed.error) next.skills = parsed.error
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true); setError('')
    const payload = {
      name: form.name.trim(), email: form.email.trim(), current_skills: parsed.skills,
      completed_formations: csv(form.completed), target_metier: form.target,
      statut: form.statut, graph_enabled: item?.graph_enabled ?? true,
    }
    try {
      if (item) await api.put(`/etudiants/${item.id}`, payload)
      else await api.post('/etudiants', payload)
      onSaved(item ? 'Étudiant modifié.' : 'Étudiant ajouté.')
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
          <select value={form.target} onChange={set('target')}>
            {metiers.map((metier) => (
              <option key={metier.code} value={metier.code}>{metier.title}</option>
            ))}
          </select></Field>
        <Field label="Statut">
          <select value={form.statut} onChange={set('statut')}>
            <option value="actif">Actif</option>
            <option value="archive">Archivé</option>
          </select></Field>
      </div>
      <Field label="Compétences actuelles, une par ligne : Compétence : niveau (1 à 5)"
        error={errors.skills}>
        <textarea rows={4} value={form.skills} onChange={set('skills')}
          placeholder={'Python : 2\nSQL : 1'} /></Field>
      <Field label="Formations terminées (codes séparés par des virgules)">
        <input value={form.completed} onChange={set('completed')} placeholder="PY101, SQL101" /></Field>
    </FormShell>
  )
}
