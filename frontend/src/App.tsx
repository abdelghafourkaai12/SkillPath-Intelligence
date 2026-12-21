import { lazy, Suspense, useEffect, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  BrainCircuit,
  GraduationCap,
  Layers3,
  Network,
  Orbit,
  Sparkles,
  Target,
  Users,
} from 'lucide-react'
import { api, apiEndpoints } from './services/api'
import './App.css'

const ObservatoryScene = lazy(() => import('./components/3d/ObservatoryScene'))
const StudentUniverse = lazy(() => import('./components/StudentUniverse'))

type Metrics = {
  students: number
  formations: number
  metiers: number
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
          api.get(apiEndpoints.students),
          api.get(apiEndpoints.formations),
          api.get(apiEndpoints.metiers),
        ])

        if (!active) return

        setMetrics({
          students: Array.isArray(students.data) ? students.data.length : 0,
          formations: Array.isArray(formations.data) ? formations.data.length : 0,
          metiers: Array.isArray(metiers.data) ? metiers.data.length : 0,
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

    return () => {
      active = false
    }
  }, [])

  const stats = [
    {
      label: 'Learners',
      value: metrics.students,
      icon: Users,
      detail: 'Student profiles',
    },
    {
      label: 'Formations',
      value: metrics.formations,
      icon: GraduationCap,
      detail: 'Available formations',
    },
    {
      label: 'Career targets',
      value: metrics.metiers,
      icon: Target,
      detail: 'Professional domains',
    },
  ]

  return (
    <main className="app-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      <header className="topbar">
        <a className="brand" href="#overview">
          <span className="brand-symbol">
            <Orbit size={22} />
          </span>
          <span>
            SKILL<span className="brand-accent">PATH</span>
          </span>
          <span className="brand-edition">INTELLIGENCE</span>
        </a>

        <nav className="main-nav">
          <a className="active" href="#overview">Overview</a>
          <a href="#student-universe">Skill universe</a>
          <a href="#intelligence">Intelligence</a>
          <a href="#network">Neural network</a>
        </nav>

        <div className="system-status">
          <span className={`status-dot ${connected ? 'online' : 'offline'}`} />
          <span>
            {loading ? 'CONNECTING' : connected ? 'SYSTEM ONLINE' : 'API OFFLINE'}
          </span>
        </div>
      </header>

      <section className="hero-section" id="overview">
        <div className="hero-content">
          <div className="hero-eyebrow">
            <Sparkles size={14} />
            <span>INTELLIGENT LEARNING ECOSYSTEM</span>
          </div>

          <h1>
            Beyond
            <br />
            <span>Learning.</span>
          </h1>

          <p className="hero-description">
            Discover the connections between your skills, learning paths,
            and career ambitions. Turn educational data into your next
            opportunity.
          </p>

          <div className="hero-actions">
            <a className="primary-button" href="#student-universe">
              Explore the universe
              <ArrowUpRight size={17} />
            </a>

            <a className="secondary-button" href="#intelligence">
              <BrainCircuit size={17} />
              Explore intelligence
            </a>
          </div>

          <div className="hero-trust">
            <span className={`status-dot ${connected ? 'online' : 'offline'}`} />
            <span>
              {connected
                ? 'Connected to SkillPath data engine'
                : 'Waiting for backend connection'}
            </span>
          </div>
        </div>

        <div className="hero-visual">
          <div className="observatory-label">
            <span className="label-indicator" />
            LIVE DATA OBSERVATORY
          </div>

          <div className="observatory-container">
            <Suspense
              fallback={
                <div className="scene-loading">
                  <Orbit size={30} />
                  <span>Initializing observatory...</span>
                </div>
              }
            >
              <ObservatoryScene metrics={metrics} />
            </Suspense>
          </div>

          <div className="observatory-caption">
            <span>FIG. 01</span>
            <span>Visual representation of the learning ecosystem</span>
          </div>
        </div>
      </section>

      <section className="metrics-section" aria-label="Platform statistics">
        <div className="section-heading">
          <div>
            <span className="section-kicker">THE ECOSYSTEM</span>
            <h2>Knowledge at scale.</h2>
          </div>

          <div className="live-indicator">
            <Activity size={15} />
            <span>LIVE PLATFORM DATA</span>
          </div>
        </div>

        <div className="metrics-grid">
          {stats.map((stat) => {
            const Icon = stat.icon

            return (
              <article className="metric-card" key={stat.label}>
                <div className="metric-card-top">
                  <span className="metric-icon">
                    <Icon size={19} />
                  </span>
                  <ArrowUpRight size={17} className="metric-arrow" />
                </div>

                <div className="metric-value">
                  {loading ? '—' : stat.value.toLocaleString()}
                </div>

                <div className="metric-label">{stat.label}</div>
                <div className="metric-detail">{stat.detail}</div>
              </article>
            )
          })}
        </div>
      </section>

      <section className="universe-section" id="student-universe">
        <div className="section-heading">
          <div>
            <span className="section-kicker">01 / STUDENT PROFILES</span>
            <h2>Explore the skill universe.</h2>
            <p>
              Discover student profiles, competencies, and educational
              journeys through real platform data.
            </p>
          </div>

          <div className="section-icon">
            <Layers3 size={23} />
          </div>
        </div>

        <Suspense
          fallback={
            <div className="section-loading">
              <Orbit size={24} />
              <span>Loading student universe...</span>
            </div>
          }
        >
          <StudentUniverse />
        </Suspense>
      </section>

      <section className="network-section" id="network">
        <div className="network-decoration">
          <Network size={24} />
        </div>

        <div>
          <span className="section-kicker">CONNECTED KNOWLEDGE</span>
          <h2>Every skill creates a connection.</h2>
          <p>
            SkillPath combines student competencies, formations, and
            professional objectives to reveal meaningful learning paths.
          </p>
        </div>

        <a href="#intelligence" className="network-link">
          Discover intelligence
          <ArrowUpRight size={17} />
        </a>
      </section>

      <footer className="app-footer">
        <a className="brand footer-brand" href="#overview">
          <span className="brand-symbol">
            <Orbit size={18} />
          </span>
          <span>
            SKILL<span className="brand-accent">PATH</span>
          </span>
        </a>

        <span>INTELLIGENT LEARNING ECOSYSTEM</span>
        <span>© 2026 SKILLPATH INTELLIGENCE</span>
      </footer>
    </main>
  )
}

export default App
