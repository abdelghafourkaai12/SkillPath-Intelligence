import { useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { ChevronDown, Search } from 'lucide-react'

export type PickerStudent = { id: string; name: string; meta?: string }

const normalize = (value: string) =>
  value.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

const MAX_SHOWN = 50

/**
 * Sélecteur d'étudiant avec recherche : la liste complète (413 noms)
 * n'est jamais rendue d'un bloc, on filtre en tapant.
 */
export default function StudentPicker({
  students,
  value,
  onChange,
  disabled = false,
  placeholder = 'Search a student…',
  label = 'Select student',
}: {
  students: PickerStudent[]
  value: string
  onChange: (id: string) => void
  disabled?: boolean
  placeholder?: string
  label?: string
}) {
  const [query, setQuery] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const [highlight, setHighlight] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  const selected = students.find((student) => student.id === value)
  const term = normalize((query ?? '').trim())
  const matches = useMemo(
    () =>
      term
        ? students.filter(
            (student) =>
              normalize(student.name).includes(term) ||
              normalize(student.meta ?? '').includes(term),
          )
        : students,
    [students, term],
  )
  const shown = matches.slice(0, MAX_SHOWN)

  const choose = (student: PickerStudent) => {
    onChange(student.id)
    setQuery(null)
    setOpen(false)
    inputRef.current?.blur()
  }

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Escape') {
      setQuery(null)
      setOpen(false)
      return
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      setOpen(true)
      setHighlight((current) => {
        const next = current + (event.key === 'ArrowDown' ? 1 : -1)
        return Math.min(Math.max(next, 0), Math.max(shown.length - 1, 0))
      })
      return
    }
    if (event.key === 'Enter' && open && shown[highlight]) {
      event.preventDefault()
      choose(shown[highlight])
    }
  }

  return (
    <div className="student-picker">
      <Search size={15} aria-hidden />
      <input
        ref={inputRef}
        role="combobox"
        aria-label={label}
        aria-expanded={open}
        aria-controls="student-picker-list"
        aria-autocomplete="list"
        value={query ?? selected?.name ?? ''}
        placeholder={students.length ? placeholder : 'No students available'}
        disabled={disabled || students.length === 0}
        onFocus={(event) => {
          setQuery('')
          setHighlight(0)
          setOpen(true)
          event.target.select()
        }}
        onChange={(event) => {
          setQuery(event.target.value)
          setHighlight(0)
          setOpen(true)
        }}
        onKeyDown={onKeyDown}
        onBlur={() => {
          // Laisser le clic sur une option passer avant de fermer.
          window.setTimeout(() => {
            setOpen(false)
            setQuery(null)
          }, 120)
        }}
      />
      <ChevronDown size={15} aria-hidden />
      {open && (
        <div className="student-picker-menu" id="student-picker-list" role="listbox">
          {shown.map((student, index) => (
            <button
              type="button"
              role="option"
              aria-selected={student.id === value}
              key={student.id}
              className={`student-picker-option ${index === highlight ? 'highlighted' : ''} ${
                student.id === value ? 'selected' : ''
              }`}
              onMouseEnter={() => setHighlight(index)}
              onMouseDown={(event) => {
                event.preventDefault()
                choose(student)
              }}
            >
              <strong className="bidi-isolate">{student.name}</strong>
              {student.meta && <small className="bidi-isolate">{student.meta}</small>}
            </button>
          ))}
          {matches.length === 0 && (
            <p className="student-picker-empty">No student matches “{query}”.</p>
          )}
          {matches.length > shown.length && (
            <p className="student-picker-empty">
              Showing {shown.length} of {matches.length} — keep typing to narrow down.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
