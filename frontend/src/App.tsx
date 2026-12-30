
import { Component, lazy, Suspense, useEffect, useState, type ReactNode } from 'react'
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  BrainCircuit,
  BriefcaseBusiness,
  ChevronRight,
  Command,
  GraduationCap,
  LayoutDashboard,
  Menu,
  Network,
  Orbit,
  Search,
  Sparkles,
  Target,
  Users,
  X,
} from 'lucide-react'
import {
  BrowserRouter,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom'
import { api, apiEndpoints } from './services/api'
import {
  AddButton, ConfirmDelete, FormationForm, ItemActions, MetierForm, SyncNotice, Toast,
  type FormationItem, type MetierItem,
} from './components/Crud'
import './App.css'

const ObservatoryScene = lazy(() => import('./components/3d/ObservatoryScene'))

// If WebGL is unavailable, the 3D scene must not take the whole app down.
class SceneErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    if (this.state.failed) {
      return <LoadingState label="3D observatory unavailable on this device." />
    }
    return this.props.children
  }
}

const StudentUniverse = lazy(() => import('./components/StudentUniverse'))
const LearningPaths = lazy(() => import('./components/LearningPaths'))

type Metrics = {
  students: number
  formations: number
  metiers: number
}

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

const navigation = [
  {
    label: 'WORKSPACE',
    items: [
      { label: 'Overview', path: '/', icon: LayoutDashboard },
      { label: 'Students', path: '/students', icon: Users },
    ],
  },
  {
    label: 'LEARNING',
    items: [
      { label: 'Formations', path: '/formations', icon: GraduationCap },
      { label: 'Learning paths', path: '/learning-paths', icon: BookOpen },
      { label: 'Career targets', path: '/careers', icon: BriefcaseBusiness },
    ],
  },
  {
    label: 'ANALYTICS',
    items: [
      { label: 'Knowledge graph', path: '/knowledge-graph', icon: Network },
    ],
  },
]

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

function getName(item: RecordItem) {
  return item.nom || item.name || item.titre || item.title || 'Untitled'
}

function LoadingState({ label = 'Loading workspace...' }: { label?: string }) {
  return (
    <div className="page-loading">
      <span className="loading-spinner" />
      <span>{label}</span>
    </div>
  )
}

function Sidebar({
  mobileOpen,
  onClose,
}: {
  mobileOpen: boolean
  onClose: () => void
}) {
  return (
    <>
      {mobileOpen && <button className="sidebar-backdrop" onClick={onClose} aria-label="Close menu" />}
      <aside className={`sidebar ${mobileOpen ? 'sidebar-open' : ''}`}>
        <div className="sidebar-brand">
          <span className="brand-mark"><Orbit size={21} /></span>
          <span className="brand-name">skill<span>path</span></span>
          <button className="sidebar-close" onClick={onClose} aria-label="Close sidebar">
            <X size={18} />
          </button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">S</div>
          <div className="workspace-copy">
            <strong>SkillPath</strong>
            <span>Intelligence workspace</span>
          </div>
          <ChevronRight size={15} />
        </div>

        <nav className="sidebar-navigation">
          {navigation.map((group) => (
            <div className="nav-group" key={group.label}>
              <span className="nav-group-label">{group.label}</span>
              {group.items.map((item) => {
                const Icon = item.icon
                return (
                  <NavLink
                    end={item.path === '/'}
                    to={item.path}
                    key={item.path}
                    onClick={onClose}
                    className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}
                  >
                    <Icon size={17} strokeWidth={1.8} />
                    <span>{item.label}</span>
                    {item.path === '/' && <span className="nav-active-dot" />}
                  </NavLink>
                )
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <div className="help-icon"><Sparkles size={17} /></div>
            <strong>Learning, connected.</strong>
            <p>Turn educational data into meaningful opportunities.</p>
          </div>
          <div className="sidebar-version">
            <span className="version-dot" />
            SKILLPATH INTELLIGENCE
            <span>v1.0</span>
          </div>
        </div>
      </aside>
    </>
  )
}

function Topbar({
  connected,
  loading,
  onMenu,
}: {
  connected: boolean
  loading: boolean
  onMenu: () => void
}) {
  const location = useLocation()
  const current = navigation.flatMap((group) => group.items).find((item) => item.path === location.pathname)

  const titles: Record<string, string> = {
    '/learning-paths': 'Learning paths',
    '/knowledge-graph': 'Knowledge graph',
  }

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button className="mobile-menu-button" onClick={onMenu} aria-label="Open menu">
          <Menu size={20} />
        </button>
        <div className="breadcrumb">
          <span>Workspace</span>
          <ChevronRight size={14} />
          <strong>{current?.label || titles[location.pathname] || 'Overview'}</strong>
        </div>
      </div>

      <div className="topbar-right">
        <div className="system-status">
          <span className={`status-dot ${connected ? 'online' : 'offline'}`} />
          <span>{loading ? 'Connecting' : connected ? 'System online' : 'API offline'}</span>
        </div>
        <div className="topbar-divider" />
        <div className="user-avatar" title="SkillPath workspace">SK</div>
      </div>
    </header>
  )
}

function PageHeading({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string
  title: string
  description: string
  children?: React.ReactNode
}) {
  return (
    <div className="page-heading">
      <div>
        <span className="page-eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {children && <div className="page-heading-actions">{children}</div>}
    </div>
  )
}

function OverviewPage({
  metrics,
  connected,
  loading,
}: {
  metrics: Metrics
  connected: boolean
  loading: boolean
}) {
  const stats = [
    { label: 'Active learners', value: metrics.students, icon: Users, note: 'Analysed in the graph' },
    { label: 'Available formations', value: metrics.formations, icon: GraduationCap, note: 'Learning catalogue' },
    { label: 'Career targets', value: metrics.metiers, icon: Target, note: 'Professional domains' },
  ]

  return (
    <div className="page-content">
      <PageHeading
        eyebrow="YOUR LEARNING ECOSYSTEM"
        title="Good to see you."
        description="A clear view of your educational ecosystem, skills and learning opportunities."
      >
        <div className="date-chip"><Activity size={15} /> Live platform overview</div>
      </PageHeading>

      <section className="welcome-banner">
        <div className="welcome-content">
          <span className="welcome-kicker"><Sparkles size={14} /> SKILLPATH INTELLIGENCE</span>
          <h2>Turn potential into <span>progress.</span></h2>
          <p>Explore the relationships between student skills, learning resources and career ambitions.</p>
          <NavLink to="/students" className="welcome-button">
            Explore students <ArrowUpRight size={16} />
          </NavLink>
        </div>
        <div className="welcome-visual">
          <div className="welcome-orbit orbit-a" />
          <div className="welcome-orbit orbit-b" />
          <div className="welcome-orbit orbit-c" />
          <div className="welcome-core"><Orbit size={38} /></div>
          <span className="orbit-node node-one"><BrainCircuit size={17} /></span>
          <span className="orbit-node node-two"><BookOpen size={17} /></span>
          <span className="orbit-node node-three"><Target size={17} /></span>
        </div>
        <div className="welcome-index">01 — LEARN / CONNECT / GROW</div>
      </section>

      <div className="section-title-row">
        <div>
          <span className="section-eyebrow">PLATFORM OVERVIEW</span>
          <h2>Your ecosystem at a glance</h2>
        </div>
        <span className="data-caption"><span className="live-dot" /> REAL PLATFORM DATA</span>
      </div>

      <section className="stats-grid">
        {stats.map((stat, index) => {
          const Icon = stat.icon
          return (
            <article className="stat-card" key={stat.label}>
              <div className="stat-card-top">
                <span className="stat-icon"><Icon size={19} /></span>
                <span className="stat-index">0{index + 1}</span>
              </div>
              <div className="stat-value">{loading ? '—' : stat.value.toLocaleString()}</div>
              <div className="stat-label">{stat.label}</div>
              <div className="stat-note">{stat.note}</div>
              <div className="stat-bottom-line" />
            </article>
          )
        })}
      </section>

      <section className="overview-grid">
        <article className="panel observatory-panel">
          <div className="panel-heading">
            <div>
              <span className="section-eyebrow">VISUAL INTELLIGENCE</span>
              <h3>Learning observatory</h3>
            </div>
            <span className="panel-tag"><span className="live-dot" /> LIVE</span>
          </div>
          <div className="overview-scene">
            <Suspense fallback={<LoadingState label="Initializing 3D observatory..." />}>
              <SceneErrorBoundary><ObservatoryScene metrics={metrics} /></SceneErrorBoundary>
            </Suspense>
          </div>
          <div className="panel-footnote">
            <span>ECOSYSTEM MODEL</span>
            <span>Interactive data visualization</span>
          </div>
        </article>

        <article className="panel insight-panel">
          <div className="panel-heading">
            <div>
              <span className="section-eyebrow">SYSTEM STATUS</span>
              <h3>Data engine</h3>
            </div>
            <span className={`connection-badge ${connected ? 'connected' : 'disconnected'}`}>
              {connected ? 'Connected' : 'Offline'}
            </span>
          </div>
          <div className="engine-illustration"><Command size={31} /></div>
          <h4>{connected ? 'Your ecosystem is connected.' : 'Waiting for backend connection.'}</h4>
          <p>
            {connected
              ? 'SkillPath is communicating with the platform data services.'
              : 'Start the backend service to load live student and learning data.'}
          </p>
          <div className="engine-detail">
            <span>API CONNECTION</span>
            <strong>{loading ? 'Checking...' : connected ? 'Operational' : 'Unavailable'}</strong>
          </div>
          <div className="engine-detail">
            <span>DATA SOURCE</span>
            <strong>SkillPath API</strong>
          </div>
        </article>
      </section>

      <section className="quick-access-section">
        <div className="section-title-row">
          <div>
            <span className="section-eyebrow">EXPLORE THE PLATFORM</span>
            <h2>Where would you like to go?</h2>
          </div>
        </div>
        <div className="quick-access-grid">
          <NavLink to="/students" className="quick-card">
            <span className="quick-icon"><Users size={20} /></span>
            <strong>Student universe</strong>
            <span>Profiles, skills and learning journeys</span>
            <ArrowUpRight size={17} className="quick-arrow" />
          </NavLink>
          <NavLink to="/formations" className="quick-card">
            <span className="quick-icon"><GraduationCap size={20} /></span>
            <strong>Formation catalogue</strong>
            <span>Explore available learning resources</span>
            <ArrowUpRight size={17} className="quick-arrow" />
          </NavLink>
          <NavLink to="/careers" className="quick-card">
            <span className="quick-icon"><BriefcaseBusiness size={20} /></span>
            <strong>Career targets</strong>
            <span>Discover professional opportunities</span>
            <ArrowUpRight size={17} className="quick-arrow" />
          </NavLink>
        </div>
      </section>
    </div>
  )
}

function StudentsPage() {
  return (
    <div className="page-content">
      <PageHeading
        eyebrow="STUDENT DIRECTORY"
        title="Student universe."
        description="Explore student profiles, competencies, skill gaps and personalized learning recommendations."
      />
      <Suspense fallback={<LoadingState label="Loading student universe..." />}>
        <StudentUniverse />
      </Suspense>
    </div>
  )
}

function CataloguePage({ type }: { type: 'formations' | 'careers' }) {
  const [items, setItems] = useState<RecordItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<RecordItem | null | undefined>(undefined)
  const [deleting, setDeleting] = useState<RecordItem | null>(null)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [toast, setToast] = useState('')
  const [dirty, setDirty] = useState(false)

  const isFormations = type === 'formations'
  const title = isFormations ? 'Formation catalogue.' : 'Career landscape.'
  const endpoint = isFormations ? apiEndpoints.formations : apiEndpoints.metiers

  const load = () => api.get(endpoint)
    .then((response) => { setItems(getArray(response.data)); setError(false) })
    .catch(() => setError(true))
    .finally(() => setLoading(false))

  useEffect(() => { setLoading(true); load() }, [endpoint])

  const afterChange = (message: string) => {
    setEditing(undefined); setDeleting(null); setDirty(true); setToast(message)
    window.setTimeout(() => setToast(''), 4000)
    load()
  }

  const confirmDelete = async () => {
    if (!deleting) return
    setDeleteBusy(true)
    try {
      await api.delete(`${endpoint}/${deleting.id}`)
      afterChange(isFormations ? 'Formation supprimée.' : 'Métier supprimé.')
    } catch {
      setToast('Suppression impossible, réessayez.')
      window.setTimeout(() => setToast(''), 4000)
    } finally { setDeleteBusy(false) }
  }

  const filtered = items.filter((item) =>
    getName(item).toLowerCase().includes(query.toLowerCase()),
  )

  return (
    <div className="page-content">
      <PageHeading
        eyebrow={isFormations ? 'LEARNING RESOURCES' : 'PROFESSIONAL LANDSCAPE'}
        title={title}
        description={
          isFormations
            ? 'Browse the learning resources available in your educational ecosystem.'
            : 'Explore the professional destinations connected to the learning ecosystem.'
        }
      >
        <AddButton
          label={isFormations ? 'Ajouter une formation' : 'Ajouter un métier'}
          onClick={() => setEditing(null)}
        />
      </PageHeading>
      {dirty && <SyncNotice />}
      <div className="catalogue-toolbar">
        <div className="catalogue-search">
          <Search size={17} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={isFormations ? 'Search formations...' : 'Search career targets...'}
          />
        </div>
        <span className="catalogue-count">{loading ? 'Loading...' : `${filtered.length} records`}</span>
      </div>

      {loading ? (
        <LoadingState label="Loading catalogue..." />
      ) : error ? (
        <div className="empty-state">
          <Activity size={25} />
          <h3>Could not load data</h3>
          <p>Check the backend connection and try again.</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="empty-state">
          <Search size={25} />
          <h3>No matching records</h3>
          <p>Try another search term.</p>
        </div>
      ) : (
        <div className="catalogue-grid">
          {filtered.map((item, index) => (
            <article className="catalogue-card" key={String(item._id || item.id || index)}>
              <div className="catalogue-card-top">
                <span className="catalogue-card-icon">
                  {isFormations ? <GraduationCap size={20} /> : <BriefcaseBusiness size={20} />}
                </span>
                <span className="catalogue-number">#{String(index + 1).padStart(2, '0')}</span>
                <ItemActions name={getName(item)}
                  onEdit={() => setEditing(item)} onDelete={() => setDeleting(item)} />
              </div>
              <h3>{getName(item)}</h3>
              <p>{item.description || item.domaine || 'Part of the SkillPath learning ecosystem.'}</p>
              <div className="catalogue-card-bottom">
                <span>{isFormations ? 'LEARNING RESOURCE' : 'CAREER TARGET'}</span>
                <ArrowUpRight size={17} />
              </div>
            </article>
          ))}
        </div>
      )}
      {editing !== undefined && (isFormations ? (
        <FormationForm item={editing as FormationItem | null}
          onClose={() => setEditing(undefined)} onSaved={afterChange} />
      ) : (
        <MetierForm item={editing as MetierItem | null}
          onClose={() => setEditing(undefined)} onSaved={afterChange} />
      ))}
      {deleting && (
        <ConfirmDelete name={getName(deleting)}
          kind={isFormations ? 'la formation' : 'le métier'} busy={deleteBusy}
          onCancel={() => setDeleting(null)} onConfirm={confirmDelete} />
      )}
      <Toast message={toast} />
    </div>
  )
}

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
}

function KnowledgeGraphPage() {
  const [students, setStudents] = useState<RecordItem[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [nodes, setNodes] = useState<GraphNode[]>([])
  const [edges, setEdges] = useState<GraphEdge[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    api.get(apiEndpoints.activeStudents)
      .then((response) => {
        if (!active) return
        const records = getArray(response.data)
        setStudents(records)
        setSelectedId(String(records[0]?.id ?? ''))
      })
      .catch(() => { if (active) setError(true) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    setLoading(true)
    setError(false)
    api.get(apiEndpoints.studentGraph(selectedId))
      .then((response) => {
        if (!active) return
        setNodes(response.data.nodes ?? [])
        setEdges(response.data.edges ?? [])
      })
      .catch(() => { if (active) setError(true) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [selectedId])

  const nodeName = (node: GraphNode) =>
    String(node.properties.title ?? node.properties.name ?? node.properties.nom ??
           node.properties.code ?? node.labels[0] ?? node.id)
  const byId = new Map(nodes.map((node) => [node.id, node]))
  const groups = nodes.reduce<Record<string, GraphNode[]>>((acc, node) => {
    const label = node.labels[0] ?? 'Node'
    acc[label] = [...(acc[label] ?? []), node]
    return acc
  }, {})

  return (
    <div className="page-content">
      <PageHeading
        eyebrow="CONNECTED KNOWLEDGE"
        title="Knowledge graph."
        description="Everything connected to one active learner in Neo4j: skills, completed formations and career target."
      />
      <div className="catalogue-toolbar">
        <select
          aria-label="Select student"
          value={selectedId}
          onChange={(event) => setSelectedId(event.target.value)}
          disabled={students.length === 0}
        >
          {students.map((student) => (
            <option key={String(student.id)} value={String(student.id)}>
              {getName(student)}
            </option>
          ))}
        </select>
        <span className="catalogue-count">
          {loading ? 'Loading...' : `${nodes.length} nodes · ${edges.length} relationships`}
        </span>
      </div>
      {loading ? (
        <LoadingState label="Loading graph..." />
      ) : error ? (
        <div className="empty-state">
          <Activity size={25} />
          <h3>Could not load the graph</h3>
          <p>Check the backend and Neo4j synchronization, then try again.</p>
        </div>
      ) : (
        <>
          <section className="catalogue-grid">
            {Object.entries(groups).map(([label, items]) => (
              <article className="catalogue-card" key={label}>
                <div className="catalogue-card-top">
                  <span className="catalogue-card-icon"><Network size={20} /></span>
                  <span className="catalogue-number">{items.length}</span>
                </div>
                <h3>{label}</h3>
                <p>{items.map(nodeName).join(' · ')}</p>
              </article>
            ))}
          </section>
          <section className="catalogue-grid">
            {edges.map((edge) => (
              <article className="catalogue-card" key={edge.id}>
                <h3>{edge.type}</h3>
                <p>
                  {byId.get(edge.source) ? nodeName(byId.get(edge.source)!) : edge.source}
                  {' → '}
                  {byId.get(edge.target) ? nodeName(byId.get(edge.target)!) : edge.target}
                </p>
              </article>
            ))}
          </section>
        </>
      )}
    </div>
  )
}


function AppLayout({
  metrics,
  connected,
  loading,
}: {
  metrics: Metrics
  connected: boolean
  loading: boolean
}) {
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="app-shell">
      <Sidebar mobileOpen={mobileOpen} onClose={() => setMobileOpen(false)} />
      <main className="main-area">
        <Topbar connected={connected} loading={loading} onMenu={() => setMobileOpen(true)} />
        <Routes>
          <Route path="/" element={<OverviewPage metrics={metrics} connected={connected} loading={loading} />} />
          <Route path="/students" element={<StudentsPage />} />
          <Route path="/intelligence" element={<Navigate to="/students" replace />} />
          <Route path="/formations" element={<CataloguePage type="formations" />} />
          <Route path="/careers" element={<CataloguePage type="careers" />} />
          <Route path="/learning-paths" element={<LearningPaths />} />
          <Route path="/knowledge-graph" element={<KnowledgeGraphPage />} />
          <Route path="/settings" element={<Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        <footer className="app-footer">
          <span>© 2026 SKILLPATH INTELLIGENCE</span>
          <span>LEARN · CONNECT · GROW</span>
        </footer>
      </main>
    </div>
  )
}

function App() {
  const [metrics, setMetrics] = useState<Metrics>({
    students: 0,
    formations: 0,
    metiers: 0,
  })
  const [connected, setConnected] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true

    async function loadData() {
      try {
        const [health, students, formations, metiers] = await Promise.all([
          api.get(apiEndpoints.health),
          api.get(apiEndpoints.activeStudents),
          api.get(apiEndpoints.formations),
          api.get(apiEndpoints.metiers),
        ])

        if (!active) return

        setMetrics({
          students: getArray(students.data).length,
          formations: getArray(formations.data).length,
          metiers: getArray(metiers.data).length,
        })
        setConnected(health.data.status === 'ok')
      } catch (error) {
        console.error('SkillPath API connection failed:', error)
        if (active) setConnected(false)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadData()
    return () => { active = false }
  }, [])

  return (
    <BrowserRouter>
      <AppLayout metrics={metrics} connected={connected} loading={loading} />
    </BrowserRouter>
  )
}

export default App

