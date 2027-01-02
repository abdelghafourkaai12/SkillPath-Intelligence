import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { Activity, Minus, Plus, RefreshCw } from 'lucide-react'
import { api, apiEndpoints } from '../services/api'
import { syncStateFrom, type SyncState } from '../services/sync'
import StudentPicker from './StudentPicker'

type GraphNode = {
  id: string
  labels: string[]
  properties: Record<string, unknown>
}

type GraphEdge = {
  id: string
  type: string
  source: string
  target: string
  properties: Record<string, unknown>
}

type Student = { id: string; name: string; meta?: string }

const WIDTH = 920
const HEIGHT = 560
const CENTER = { x: WIDTH / 2, y: HEIGHT / 2 }

const LABEL_ORDER = ['Competence', 'Formation', 'Metier', 'Domaine']
const LABEL_STYLE: Record<string, { fill: string; stroke: string; text: string }> = {
  Etudiant: { fill: '#123C3A', stroke: '#123C3A', text: '#FFFCF6' },
  Competence: { fill: '#DDEEE7', stroke: '#0F6B5F', text: '#123C3A' },
  Formation: { fill: '#FDE3D8', stroke: '#E4572E', text: '#123C3A' },
  Metier: { fill: '#FFFCF6', stroke: '#123C3A', text: '#123C3A' },
  Domaine: { fill: '#F7F3EA', stroke: '#7C8B85', text: '#425A53' },
}
const fallbackStyle = { fill: '#FFFCF6', stroke: '#0F6B5F', text: '#123C3A' }

function getArray(data: unknown): Record<string, unknown>[] {
  if (Array.isArray(data)) return data as Record<string, unknown>[]
  if (data && typeof data === 'object') {
    const value = data as Record<string, unknown>
    for (const key of ['data', 'items', 'results', 'etudiants']) {
      if (Array.isArray(value[key])) return value[key] as Record<string, unknown>[]
    }
  }
  return []
}

const nodeLabel = (node: GraphNode) => node.labels[0] ?? 'Node'
const nodeName = (node: GraphNode) =>
  String(
    node.properties.title ?? node.properties.name ?? node.properties.nom ??
      node.properties.code ?? nodeLabel(node),
  )

/** Niveau d'une relation POSSEDE, quel que soit le nom du champ renvoyé. */
function edgeLevel(edge: GraphEdge): number | null {
  const candidates = [
    edge.properties.niveau, edge.properties.level, edge.properties.niveau_actuel,
    edge.properties.value,
    (edge as unknown as Record<string, unknown>).niveau,
    (edge as unknown as Record<string, unknown>).level,
  ]
  for (const candidate of candidates) {
    const value = Number(candidate)
    if (candidate !== undefined && candidate !== null && Number.isFinite(value)) return value
  }
  return null
}

function normalizeEdge(raw: Record<string, unknown>, index: number): GraphEdge {
  return {
    id: String(raw.id ?? `edge-${index}`),
    type: String(raw.type ?? 'RELATION'),
    source: String(raw.source ?? raw.start_node ?? raw.from ?? raw.source_id ?? ''),
    target: String(raw.target ?? raw.end_node ?? raw.to ?? raw.target_id ?? ''),
    properties: (raw.properties ?? raw.props ?? {}) as Record<string, unknown>,
  }
}

const truncate = (value: string, max = 20) =>
  value.length > max ? `${value.slice(0, max - 1)}…` : value

export default function KnowledgeGraphPage() {
  const [students, setStudents] = useState<Student[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [nodes, setNodes] = useState<GraphNode[]>([])
  const [edges, setEdges] = useState<GraphEdge[]>([])
  const [notice, setNotice] = useState<string | null>(null)
  const [sync, setSync] = useState<SyncState | null>(null)
  const [studentsLoading, setStudentsLoading] = useState(true)
  const [graphLoading, setGraphLoading] = useState(false)
  const [studentsError, setStudentsError] = useState(false)
  const [graphError, setGraphError] = useState(false)
  const [studentsReload, setStudentsReload] = useState(0)
  const [graphReload, setGraphReload] = useState(0)
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null)
  const [hiddenLabels, setHiddenLabels] = useState<Set<string>>(new Set())
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const dragRef = useRef<{ x: number; y: number; panX: number; panY: number } | null>(null)

  useEffect(() => {
    let active = true
    setStudentsLoading(true)
    setStudentsError(false)
    api.get(apiEndpoints.activeStudents)
      .then((response) => {
        if (!active) return
        const records = getArray(response.data)
          .map((item) => ({
            id: String(item.id ?? item._id ?? ''),
            name: String(item.name ?? item.nom ?? 'Unnamed student'),
            meta: String(item.target_metier ?? ''),
          }))
          .filter((student) => student.id)
        setStudents(records)
        setSelectedId((current) =>
          records.some((student) => student.id === current) ? current : records[0]?.id ?? '')
      })
      .catch(() => { if (active) setStudentsError(true) })
      .finally(() => { if (active) setStudentsLoading(false) })
    return () => { active = false }
  }, [studentsReload])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    setGraphLoading(true)
    setGraphError(false)
    api.get(apiEndpoints.studentGraph(selectedId))
      .then((response) => {
        if (!active) return
        const data = (response.data?.data ?? response.data) as Record<string, unknown>
        const rawNodes = (data.nodes ?? []) as GraphNode[]
        setNodes(rawNodes.map((node) => ({
          id: String(node.id),
          labels: node.labels ?? [],
          properties: node.properties ?? {},
        })))
        setEdges(((data.edges ?? data.relationships ?? []) as Record<string, unknown>[])
          .map(normalizeEdge))
        setNotice(typeof data.avertissement === 'string' ? data.avertissement : null)
        setSync(syncStateFrom(data))
        setSelectedNodeId(null)
        setHiddenLabels(new Set())
        setZoom(1)
        setPan({ x: 0, y: 0 })
      })
      .catch(() => { if (active) setGraphError(true) })
      .finally(() => { if (active) setGraphLoading(false) })
    return () => { active = false }
  }, [selectedId, graphReload])

  useEffect(() => {
    const refresh = () => {
      setStudentsReload((key) => key + 1)
      setGraphReload((key) => key + 1)
    }
    window.addEventListener('focus', refresh)
    return () => window.removeEventListener('focus', refresh)
  }, [])

  const byId = useMemo(() => new Map(nodes.map((node) => [node.id, node])), [nodes])
  const centerNode = nodes.find((node) => nodeLabel(node) === 'Etudiant') ?? nodes[0]
  const visibleNodes = nodes.filter(
    (node) => node.id === centerNode?.id || !hiddenLabels.has(nodeLabel(node)))
  const visibleIds = new Set(visibleNodes.map((node) => node.id))
  const visibleEdges = edges.filter(
    (edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target))
  const labelsPresent = [...new Set(nodes.map(nodeLabel))]
    .sort((a, b) => LABEL_ORDER.indexOf(a) - LABEL_ORDER.indexOf(b))

  const levelByNode = useMemo(() => {
    const map = new Map<string, number>()
    for (const edge of edges) {
      const level = edgeLevel(edge)
      if (level !== null) map.set(edge.target, level)
    }
    return map
  }, [edges])

  // Disposition radiale déterministe : l'étudiant au centre, les autres
  // nœuds autour, regroupés par type (compétences, formations, métier…).
  const positions = useMemo(() => {
    const map = new Map<string, { x: number; y: number; r: number }>()
    if (!centerNode) return map
    map.set(centerNode.id, { ...CENTER, r: 36 })
    const others = visibleNodes
      .filter((node) => node.id !== centerNode.id)
      .sort((a, b) =>
        LABEL_ORDER.indexOf(nodeLabel(a)) - LABEL_ORDER.indexOf(nodeLabel(b)) ||
        nodeName(a).localeCompare(nodeName(b)))
    others.forEach((node, index) => {
      const angle = -Math.PI / 2 + (index / Math.max(others.length, 1)) * Math.PI * 2
      const ring = others.length > 12 && index % 2 === 1 ? 0.78 : 1
      const level = levelByNode.get(node.id)
      map.set(node.id, {
        x: CENTER.x + Math.cos(angle) * 335 * ring,
        y: CENTER.y + Math.sin(angle) * 205 * ring,
        r: nodeLabel(node) === 'Competence' && level !== null && level !== undefined
          ? 19 + level * 2
          : nodeLabel(node) === 'Metier' ? 29 : 24,
      })
    })
    return map
  }, [visibleNodes, centerNode, levelByNode])

  const focusId = hoveredNodeId ?? selectedNodeId
  const neighbourIds = useMemo(() => {
    if (!focusId) return null
    const set = new Set([focusId])
    for (const edge of visibleEdges) {
      if (edge.source === focusId) set.add(edge.target)
      if (edge.target === focusId) set.add(edge.source)
    }
    return set
  }, [focusId, visibleEdges])

  const selectedNode = (selectedNodeId && byId.get(selectedNodeId)) || centerNode
  const selectedRelations = selectedNode
    ? edges.filter((edge) => edge.source === selectedNode.id || edge.target === selectedNode.id)
    : []

  const toggleLabel = (label: string) =>
    setHiddenLabels((current) => {
      const next = new Set(current)
      if (next.has(label)) next.delete(label)
      else next.add(label)
      return next
    })

  const onPointerDown = (event: PointerEvent<SVGSVGElement>) => {
    if ((event.target as Element).closest('[data-graph-node]')) return
    dragRef.current = { x: event.clientX, y: event.clientY, panX: pan.x, panY: pan.y }
  }
  const onPointerMove = (event: PointerEvent<SVGSVGElement>) => {
    const drag = dragRef.current
    if (!drag) return
    const rect = event.currentTarget.getBoundingClientRect()
    const scale = WIDTH / rect.width
    setPan({
      x: drag.panX + (event.clientX - drag.x) * scale,
      y: drag.panY + (event.clientY - drag.y) * scale,
    })
  }
  const endDrag = () => { dragRef.current = null }

  const syncWarning = sync?.status === 'failed'
    ? `Synchronisation Neo4j incomplète${sync.warning ? ` : ${sync.warning}` : ''} — ce graphe peut ne pas refléter les dernières données MongoDB.`
    : null
  const banner = syncWarning ?? notice

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <span className="page-eyebrow">CONNECTED KNOWLEDGE</span>
          <h1>Knowledge graph.</h1>
          <p>Everything connected to one active learner in Neo4j: skills with their
            POSSEDE levels, completed formations and career target. Click a node to inspect it.</p>
        </div>
      </div>

      <div className="catalogue-toolbar graph-toolbar">
        <StudentPicker
          students={students}
          value={selectedId}
          onChange={setSelectedId}
          disabled={studentsLoading}
          placeholder={studentsLoading ? 'Loading students…' : 'Search a student…'}
        />
        <span className="catalogue-count">
          {graphLoading || studentsLoading
            ? 'Loading…'
            : `${nodes.length} ${nodes.length === 1 ? 'node' : 'nodes'} · ` +
              `${edges.length} ${edges.length === 1 ? 'relationship' : 'relationships'}`}
        </span>
      </div>

      {banner && (
        <div className={`crud-sync-notice ${syncWarning ? 'crud-sync-failed' : ''}`}
          role={syncWarning ? 'alert' : 'status'}>
          <span>{banner}</span>
        </div>
      )}

      {studentsError ? (
        <div className="empty-state">
          <Activity size={25} />
          <h3>Could not load students</h3>
          <p>Check the backend connection, then try again.</p>
          <button type="button" className="graph-retry"
            onClick={() => setStudentsReload((key) => key + 1)}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      ) : graphError ? (
        <div className="empty-state">
          <Activity size={25} />
          <h3>Could not load the graph</h3>
          <p>Check the backend and Neo4j synchronization, then try again.</p>
          <button type="button" className="graph-retry"
            onClick={() => setGraphReload((key) => key + 1)}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      ) : graphLoading || studentsLoading ? (
        <div className="page-loading">
          <span className="loading-spinner" />
          <span>Loading graph…</span>
        </div>
      ) : nodes.length === 0 ? (
        <div className="empty-state">
          <Activity size={25} />
          <h3>No graph data for this learner</h3>
          <p>The learner has no node in Neo4j yet — check the synchronization.</p>
        </div>
      ) : (
        <>
          <div className="graph-legend" aria-label="Filter node types">
            {labelsPresent.map((label) => {
              const style = LABEL_STYLE[label] ?? fallbackStyle
              const hidden = hiddenLabels.has(label)
              const count = nodes.filter((node) => nodeLabel(node) === label).length
              return (
                <button
                  type="button"
                  key={label}
                  className={`graph-legend-chip ${hidden ? 'is-hidden' : ''}`}
                  aria-pressed={!hidden}
                  disabled={label === 'Etudiant'}
                  onClick={() => toggleLabel(label)}
                >
                  <span className="graph-legend-dot"
                    style={{ background: style.fill, borderColor: style.stroke }} />
                  {label} · {count}
                </button>
              )
            })}
            <span className="graph-zoom">
              <button type="button" aria-label="Zoom out"
                onClick={() => setZoom((value) => Math.max(0.6, value - 0.15))}>
                <Minus size={14} />
              </button>
              <button type="button" aria-label="Reset view"
                onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }) }}>
                {Math.round(zoom * 100)}%
              </button>
              <button type="button" aria-label="Zoom in"
                onClick={() => setZoom((value) => Math.min(1.8, value + 0.15))}>
                <Plus size={14} />
              </button>
            </span>
          </div>

          <div className="graph-layout">
            <div className="graph-canvas-card">
              <svg
                className="graph-svg"
                viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
                role="img"
                aria-label={`Knowledge graph of ${centerNode ? nodeName(centerNode) : 'the selected learner'}`}
                onPointerDown={onPointerDown}
                onPointerMove={onPointerMove}
                onPointerUp={endDrag}
                onPointerLeave={endDrag}
                onClick={(event) => {
                  if (!(event.target as Element).closest('[data-graph-node]'))
                    setSelectedNodeId(null)
                }}
              >
                <defs>
                  <marker id="graph-arrow" viewBox="0 0 10 10" refX="9" refY="5"
                    markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 0 L 10 5 L 0 10 z" fill="#0F6B5F" />
                  </marker>
                  <marker id="graph-arrow-accent" viewBox="0 0 10 10" refX="9" refY="5"
                    markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 0 L 10 5 L 0 10 z" fill="#E4572E" />
                  </marker>
                </defs>
                <g transform={`translate(${CENTER.x + pan.x} ${CENTER.y + pan.y}) scale(${zoom}) translate(${-CENTER.x} ${-CENTER.y})`}>
                  {visibleEdges.map((edge) => {
                    const from = positions.get(edge.source)
                    const to = positions.get(edge.target)
                    if (!from || !to) return null
                    const dx = to.x - from.x
                    const dy = to.y - from.y
                    const length = Math.hypot(dx, dy) || 1
                    const startX = from.x + (dx / length) * (from.r + 2)
                    const startY = from.y + (dy / length) * (from.r + 2)
                    const endX = to.x - (dx / length) * (to.r + 7)
                    const endY = to.y - (dy / length) * (to.r + 7)
                    const level = edgeLevel(edge)
                    const dimmed = neighbourIds !== null &&
                      !(neighbourIds.has(edge.source) && neighbourIds.has(edge.target) &&
                        (edge.source === focusId || edge.target === focusId))
                    const isVise = edge.type === 'VISE'
                    const showLabel = visibleEdges.length <= 18 || edge.type === 'POSSEDE' || !dimmed
                    const labelText = level !== null ? `${edge.type} · ${level}/5` : edge.type
                    const midX = (startX + endX) / 2
                    const midY = (startY + endY) / 2
                    return (
                      <g key={edge.id} className={dimmed ? 'graph-dimmed' : ''}>
                        <line
                          x1={startX} y1={startY} x2={endX} y2={endY}
                          className={`graph-edge ${isVise ? 'graph-edge-accent' : ''}`}
                          strokeWidth={level !== null ? 1 + level * 0.55 : 1.6}
                          markerEnd={`url(#${isVise ? 'graph-arrow-accent' : 'graph-arrow'})`}
                        />
                        {showLabel && (
                          <g className="graph-edge-label">
                            <rect
                              x={midX - labelText.length * 3.4 - 5} y={midY - 9}
                              width={labelText.length * 6.8 + 10} height={18} rx={9}
                            />
                            <text x={midX} y={midY + 3.5} textAnchor="middle">{labelText}</text>
                          </g>
                        )}
                      </g>
                    )
                  })}
                  {visibleNodes.map((node) => {
                    const pos = positions.get(node.id)
                    if (!pos) return null
                    const label = nodeLabel(node)
                    const style = LABEL_STYLE[label] ?? fallbackStyle
                    const level = levelByNode.get(node.id)
                    const isSelected = selectedNode?.id === node.id
                    const dimmed = neighbourIds !== null && !neighbourIds.has(node.id)
                    return (
                      <g
                        key={node.id}
                        data-graph-node
                        className={`graph-node ${dimmed ? 'graph-dimmed' : ''}`}
                        transform={`translate(${pos.x} ${pos.y})`}
                        role="button"
                        tabIndex={0}
                        aria-label={`${label}: ${nodeName(node)}${level != null ? `, level ${level} of 5` : ''}`}
                        onClick={() => setSelectedNodeId(node.id)}
                        onMouseEnter={() => setHoveredNodeId(node.id)}
                        onMouseLeave={() => setHoveredNodeId(null)}
                        onFocus={() => setHoveredNodeId(node.id)}
                        onBlur={() => setHoveredNodeId(null)}
                        onKeyDown={(event) => {
                          if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault()
                            setSelectedNodeId(node.id)
                          }
                        }}
                      >
                        <title>{`${label} — ${nodeName(node)}${level != null ? ` (niveau ${level}/5)` : ''}`}</title>
                        {isSelected && <circle r={pos.r + 7} className="graph-node-halo" />}
                        <circle r={pos.r} fill={style.fill} stroke={style.stroke}
                          strokeWidth={isSelected ? 3 : 2} />
                        <text className="graph-node-initial" fill={style.text} y={1}>
                          {nodeName(node).charAt(0).toUpperCase()}
                        </text>
                        {level != null && (
                          <g transform={`translate(${pos.r - 4} ${-pos.r + 4})`}>
                            <circle r={11} className="graph-level-badge" />
                            <text className="graph-level-text" y={3.5}>{level}/5</text>
                          </g>
                        )}
                        <text className="graph-node-name" y={pos.r + 17}>
                          {truncate(nodeName(node), label === 'Etudiant' ? 26 : 20)}
                        </text>
                        <text className="graph-node-type" y={pos.r + 31}>{label}</text>
                      </g>
                    )
                  })}
                </g>
              </svg>
              <p className="graph-hint">
                Drag to pan · click a node to inspect it · POSSEDE thickness and badge show the level.
              </p>
            </div>

            {selectedNode && (
              <aside className="graph-details" aria-live="polite">
                <span className="section-eyebrow">{nodeLabel(selectedNode).toUpperCase()}</span>
                <h3 className="bidi-isolate">{nodeName(selectedNode)}</h3>
                {levelByNode.get(selectedNode.id) != null && (
                  <p className="graph-details-level">
                    POSSEDE · niveau {levelByNode.get(selectedNode.id)}/5
                  </p>
                )}
                <dl>
                  {Object.entries(selectedNode.properties)
                    .filter(([key, value]) =>
                      !['id', '_id', 'name', 'nom', 'title'].includes(key) &&
                      value !== null && value !== '' &&
                      (typeof value === 'string' || typeof value === 'number' ||
                        typeof value === 'boolean'))
                    .slice(0, 6)
                    .map(([key, value]) => (
                      <div key={key}>
                        <dt>{key}</dt>
                        <dd className="bidi-isolate">{String(value)}</dd>
                      </div>
                    ))}
                </dl>
                <h4>Relations ({selectedRelations.length})</h4>
                <ul className="graph-relation-list">
                  {selectedRelations.map((edge) => {
                    const otherId = edge.source === selectedNode.id ? edge.target : edge.source
                    const other = byId.get(otherId)
                    const level = edgeLevel(edge)
                    return (
                      <li key={edge.id}>
                        <button type="button" disabled={!other}
                          onClick={() => other && setSelectedNodeId(other.id)}>
                          <span>
                            {edge.source === selectedNode.id ? '→' : '←'} {edge.type}
                            {level !== null ? ` · ${level}/5` : ''}
                          </span>
                          <strong>{other ? nodeName(other) : otherId}</strong>
                        </button>
                      </li>
                    )
                  })}
                  {selectedRelations.length === 0 && <li>No relation for this node.</li>}
                </ul>
              </aside>
            )}
          </div>

          <details className="graph-relations-details">
            <summary>
              All {edges.length} {edges.length === 1 ? 'relationship' : 'relationships'} as a list
            </summary>
            <ul>
              {edges.map((edge) => {
                const level = edgeLevel(edge)
                return (
                  <li key={edge.id}>
                    <strong>{byId.get(edge.source) ? nodeName(byId.get(edge.source)!) : edge.source}</strong>
                    {' — '}{edge.type}{level !== null ? ` (niveau ${level}/5)` : ''}{' → '}
                    <strong>{byId.get(edge.target) ? nodeName(byId.get(edge.target)!) : edge.target}</strong>
                  </li>
                )
              })}
            </ul>
          </details>
        </>
      )}
    </div>
  )
}
