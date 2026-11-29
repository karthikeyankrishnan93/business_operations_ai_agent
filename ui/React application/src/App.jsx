import { useCallback, useEffect, useState } from 'react'
import './App.css'

const API_URL = 'http://127.0.0.1:8000'

const suggestions = [
  {
    icon: '▥',
    title: 'Sales Performance',
    description: 'Generate a monthly sales performance report.',
    prompt: 'Generate a monthly sales performance report for October 2026.',
  },
  {
    icon: '⌕',
    title: 'Business Insights',
    description: 'Analyze business performance and identify opportunities.',
    prompt: 'Analyze business performance and identify key opportunities.',
  },
  {
    icon: '▤',
    title: 'Knowledge Search',
    description: 'Search company policies and business documents.',
    prompt: 'Search the knowledge base for relevant company policies.',
  },
]

function formatDate(value) {
  if (!value) return 'Date unavailable'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleString()
}

function statusClass(status = '') {
  const value = String(status).toLowerCase()
  if (['completed', 'approved', 'success'].includes(value)) return 'status-success'
  if (['pending', 'awaiting_approval', 'running'].includes(value)) return 'status-pending'
  if (['rejected', 'failed', 'blocked', 'error'].includes(value)) return 'status-danger'
  return 'status-neutral'
}

function App() {
  const [goal, setGoal] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [run, setRun] = useState(null)
  const [runHistory, setRunHistory] = useState([])
  const [steps, setSteps] = useState([])
  const [pendingActions, setPendingActions] = useState([])
  const [reviewing, setReviewing] = useState('')
  const [backendStatus, setBackendStatus] = useState('Checking...')
  const [activeView, setActiveView] = useState('workspace')
  const [timelineLoading, setTimelineLoading] = useState(false)

  const checkBackend = useCallback(async () => {
    try {
      const response = await fetch(`${API_URL}/health`)
      if (!response.ok) throw new Error('Backend unavailable')
      setBackendStatus('Connected')
    } catch {
      setBackendStatus('Disconnected')
    }
  }, [])

  const loadPendingActions = useCallback(async () => {
    try {
      const response = await fetch(`${API_URL}/actions/pending`)
      if (!response.ok) throw new Error('Could not load pending actions')
      const data = await response.json()
      setPendingActions(Array.isArray(data) ? data : data.actions || [])
    } catch (err) {
      setError(err.message)
    }
  }, [])

  const loadRunSteps = useCallback(async (runId) => {
    if (!runId) {
      setSteps([])
      return
    }

    setTimelineLoading(true)
    try {
      const response = await fetch(`${API_URL}/runs/${encodeURIComponent(runId)}/steps`)
      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail || 'Unable to load execution timeline.')
      }
      setSteps(Array.isArray(data.steps) ? data.steps : [])
    } catch (err) {
      setSteps([])
      setError(err.message)
    } finally {
      setTimelineLoading(false)
    }
  }, [])

  useEffect(() => {
    checkBackend()
    loadPendingActions()

    const interval = window.setInterval(() => {
      checkBackend()
      loadPendingActions()
    }, 10000)

    return () => window.clearInterval(interval)
  }, [checkBackend, loadPendingActions])

  const startAgent = async () => {
    if (!goal.trim()) {
      setError('Please enter a business goal.')
      return
    }

    setLoading(true)
    setError('')
    setSteps([])

    try {
      const response = await fetch(`${API_URL}/runs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_input: goal.trim() }),
      })

      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail || 'Agent execution failed.')
      }

      setRun(data)
      setRunHistory(previous => {
        const withoutDuplicate = previous.filter(item => item.run_id !== data.run_id)
        return [data, ...withoutDuplicate]
      })
      setActiveView('workspace')
      await Promise.all([loadPendingActions(), loadRunSteps(data.run_id)])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const reviewAction = async (actionId, decision) => {
    setReviewing(actionId)
    setError('')

    try {
      const response = await fetch(`${API_URL}/actions/${actionId}/${decision}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reviewer: 'Dashboard Reviewer',
          comment: decision === 'approve'
            ? 'Approved through dashboard'
            : 'Rejected through dashboard',
        }),
      })

      const data = await response.json()
      if (!response.ok) {
        throw new Error(data.detail || 'Approval operation failed.')
      }

      setRun(previous => previous
        ? { ...previous, status: data.run_status || previous.status, response: data.response || previous.response }
        : previous)

      setRunHistory(previous => previous.map(item => (
        item.run_id === run?.run_id
          ? { ...item, status: data.run_status || item.status, response: data.response || item.response }
          : item
      )))

      await loadPendingActions()
      if (run?.run_id) await loadRunSteps(run.run_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setReviewing('')
    }
  }

  const openRun = async (selectedRun) => {
    setRun(selectedRun)
    setError('')
    setActiveView('workspace')
    await loadRunSteps(selectedRun.run_id)
  }

  const newConversation = () => {
    setGoal('')
    setRun(null)
    setSteps([])
    setError('')
    setActiveView('workspace')
  }

  const selectSuggestion = (prompt) => {
    setGoal(prompt)
    setActiveView('workspace')
  }

  const navigation = [
    { id: 'workspace', icon: '▣', label: 'Agent Workspace' },
    { id: 'history', icon: '◷', label: 'Run History', count: runHistory.length },
    { id: 'approvals', icon: '✓', label: 'Approvals', count: pendingActions.length },
  ]

  const pageTitle = activeView === 'history'
    ? 'Run History'
    : activeView === 'approvals'
      ? 'Approvals'
      : 'Agent Workspace'

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">O</div>
          <div>
            <h2>Operations AI</h2>
            <span>Intelligent Workspace</span>
          </div>
        </div>

        <button className="new-chat" onClick={newConversation}>
          <span className="new-chat-plus">＋</span>
          New Conversation
        </button>

        <div className="sidebar-label">WORKSPACE</div>
        <nav className="navigation" aria-label="Main navigation">
          {navigation.map(item => (
            <button
              type="button"
              key={item.id}
              className={`nav-item ${activeView === item.id ? 'active' : ''}`}
              onClick={() => {
                setError('')
                setActiveView(item.id)
                if (item.id === 'workspace' && run?.run_id) loadRunSteps(run.run_id)
                if (item.id === 'approvals') loadPendingActions()
              }}
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.label}</span>
              {item.count > 0 && <span className="nav-count">{item.count}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className={`status-dot ${backendStatus === 'Connected' ? '' : 'offline'}`} />
            <div>
              <small>BACKEND STATUS</small>
              <strong>{backendStatus}</strong>
            </div>
          </div>
          <div className="sidebar-footer">
            <span className="footer-avatar">A</span>
            <div>
              <strong>Agent Workspace</strong>
              <small>Business Operations</small>
            </div>
          </div>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-separator">/</span>
            <strong>{pageTitle}</strong>
          </div>
          <div className="topbar-right">
            <span className="environment-tag"><span className="environment-dot" /> LIVE ENVIRONMENT</span>
            <div className="user-profile">A</div>
          </div>
        </header>

        <div className="content">
          {error && (
            <div className="error-message" role="alert">
              <div>
                <strong>Something went wrong</strong>
                <p>{error}</p>
              </div>
              <button type="button" aria-label="Dismiss error" onClick={() => setError('')}>×</button>
            </div>
          )}

          {activeView === 'workspace' && (
            <>
              <section className="welcome-section">
                <span className="welcome-badge"><span>✦</span> BUSINESS OPERATIONS AI</span>
                <h1>Turn your goals into <span>intelligent actions.</span></h1>
                <p>Your AI operations assistant is ready to help you analyze, automate and manage business workflows with human approval for sensitive actions.</p>
              </section>

              <section className="chat-card">
                <div className="composer-heading">
                  <div className="composer-icon">✦</div>
                  <div>
                    <h3>What would you like to accomplish?</h3>
                    <p>Describe your business goal in natural language.</p>
                  </div>
                </div>
                <textarea
                  value={goal}
                  onChange={event => setGoal(event.target.value)}
                  placeholder="Example: Generate a monthly sales performance report for October 2026..."
                  disabled={loading}
                  onKeyDown={event => {
                    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') startAgent()
                  }}
                />
                <div className="composer-footer">
                  <span>⌑ Sensitive actions require your approval</span>
                  <button onClick={startAgent} disabled={loading || backendStatus !== 'Connected'}>
                    {loading ? <><span className="button-spinner" /> Running Agent...</> : <>Run Agent <span>→</span></>}
                  </button>
                </div>
              </section>

              <section className="suggestion-section">
                <div className="section-heading">
                  <div>
                    <h3>Explore possibilities</h3>
                    <p>Choose a starting point for your next task.</p>
                  </div>
                </div>
                <div className="suggestion-grid">
                  {suggestions.map(item => (
                    <button className="suggestion-card" key={item.title} onClick={() => selectSuggestion(item.prompt)}>
                      <span className="suggestion-icon">{item.icon}</span>
                      <strong>{item.title}</strong>
                      <p>{item.description}</p>
                      <span className="suggestion-arrow">↗</span>
                    </button>
                  ))}
                </div>
              </section>

              <section className="dashboard-grid">
                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h3>Execution Activity</h3>
                      <p>Safe summaries of agent actions</p>
                    </div>
                    <span className="live-label">● ACTIVITY</span>
                  </div>
                  {!run ? (
                    <div className="empty-state">
                      <div className="empty-icon">◷</div>
                      <strong>No execution yet</strong>
                      <p>Your agent activity will appear here.</p>
                    </div>
                  ) : (
                    <div className="timeline">
                      {timelineLoading ? <p className="muted-text">Loading execution timeline...</p> : steps.length === 0 ? (
                        <p className="muted-text">No timeline events were recorded for this run.</p>
                      ) : steps.map((step, index) => (
                        <div className="timeline-item" key={step.step_id ?? `${step.event_type}-${index}`}>
                          <span className="timeline-marker">{index + 1}</span>
                          <div className="timeline-body">
                            <div className="timeline-title-row">
                              <strong>{step.action || step.event_type || 'Agent event'}</strong>
                              <span className={`status-pill ${statusClass(step.status)}`}>{step.status || 'Recorded'}</span>
                            </div>
                            <p>{step.summary || 'Agent activity recorded.'}</p>
                            {step.observation && <small>{typeof step.observation === 'string' ? step.observation : JSON.stringify(step.observation)}</small>}
                            <div className="timeline-meta">
                              <span>{formatDate(step.created_at)}</span>
                              <span>{step.tokens_used ?? 0} tokens</span>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h3>Pending Approvals</h3>
                      <p>Human review for sensitive actions</p>
                    </div>
                    <span className="count">{pendingActions.length}</span>
                  </div>
                  {pendingActions.length === 0 ? (
                    <div className="empty-state">
                      <div className="empty-icon success-icon">✓</div>
                      <strong>All clear</strong>
                      <p>No actions waiting for approval.</p>
                    </div>
                  ) : pendingActions.slice(0, 3).map(action => (
                    <ApprovalCard key={action.action_id} action={action} reviewing={reviewing} onReview={reviewAction} />
                  ))}
                  {pendingActions.length > 0 && (
                    <button className="text-link" onClick={() => setActiveView('approvals')}>View all approvals →</button>
                  )}
                </div>

                <div className="panel result-panel">
                  <div className="panel-heading">
                    <div>
                      <h3>Final Answer</h3>
                      <p>Your agent's execution result</p>
                    </div>
                    {run && <span className={`status-pill ${statusClass(run.status)}`}>{run.status}</span>}
                  </div>
                  <div className="answer-content">
                    {run?.response || 'Your final agent response will appear here.'}
                  </div>
                  <div className="metrics">
                    <Metric icon="◈" value={run?.tokens_used ?? '—'} label="Total Tokens" />
                    <Metric
                      icon="₹"
                      value={
                        run?.execution_cost_inr != null
                          ? `₹${Number(run.execution_cost_inr).toFixed(6)}`
                          : '—'
                      }
                      label="Execution Cost"
                    />
                    <Metric icon="✓" value={run?.status ?? '—'} label="Run Status" />
                  </div>
                  {run?.run_id && <div className="run-id">RUN ID <span>{run.run_id}</span></div>}
                </div>
              </section>
            </>
          )}

          {activeView === 'history' && (
            <section className="page-section">
              <div className="page-heading">
                <div>
                  <span className="welcome-badge">EXECUTION MONITORING</span>
                  <h1>Run <span>History</span></h1>
                  <p>Review agent runs created during this browser session.</p>
                </div>
                <button className="secondary-button" onClick={newConversation}>＋ New run</button>
              </div>
              {runHistory.length === 0 ? (
                <div className="panel large-empty">
                  <div className="empty-icon">◷</div>
                  <h3>No runs in this session</h3>
                  <p>Start an agent task and its run will appear here.</p>
                  <button className="primary-button" onClick={() => setActiveView('workspace')}>Go to Agent Workspace</button>
                </div>
              ) : (
                <div className="history-list">
                  {runHistory.map((item, index) => (
                    <button className={`history-card ${run?.run_id === item.run_id ? 'selected' : ''}`} key={item.run_id} onClick={() => openRun(item)}>
                      <div className="history-card-icon">◈</div>
                      <div className="history-card-main">
                        <div className="history-card-title">
                          <strong>{item.user_input || item.goal || `Agent run ${runHistory.length - index}`}</strong>
                          <span className={`status-pill ${statusClass(item.status)}`}>{item.status || 'Unknown'}</span>
                        </div>
                        <small>Run ID: {item.run_id}</small>
                        <small>{formatDate(item.created_at || item.started_at)}</small>
                      </div>
                      <div className="history-card-stats">
                        <strong>{item.tokens_used ?? '—'}</strong>
                        <span>tokens</span>
                      </div>
                      <span className="history-open">View details →</span>
                    </button>
                  ))}
                </div>
              )}
              <p className="helper-note">Note: This history is held in the current browser session. Persistent cross-session history requires a backend list-runs endpoint.</p>
            </section>
          )}

          {activeView === 'approvals' && (
            <section className="page-section">
              <div className="page-heading">
                <div>
                  <span className="welcome-badge">HUMAN-IN-THE-LOOP</span>
                  <h1>Action <span>Approvals</span></h1>
                  <p>Review sensitive actions before the agent proceeds.</p>
                </div>
                <span className="count large-count">{pendingActions.length} pending</span>
              </div>
              {pendingActions.length === 0 ? (
                <div className="panel large-empty">
                  <div className="empty-icon success-icon">✓</div>
                  <h3>You're all caught up</h3>
                  <p>There are no actions waiting for your approval.</p>
                </div>
              ) : (
                <div className="approval-list">
                  {pendingActions.map(action => (
                    <ApprovalCard key={action.action_id} action={action} reviewing={reviewing} onReview={reviewAction} detailed />
                  ))}
                </div>
              )}
            </section>
          )}

          <footer className="page-footer">Operations AI <span>•</span> Business Operations Workspace</footer>
        </div>
      </main>
    </div>
  )
}

function Metric({ icon, value, label }) {
  return (
    <div className="metric-card">
      <span className="metric-icon">{icon}</span>
      <div>
        <strong>{value}</strong>
        <span>{label}</span>
      </div>
    </div>
  )
}

function ApprovalCard({ action, reviewing, onReview, detailed = false }) {
  return (
    <div className={`approval-item ${detailed ? 'approval-item-detailed' : ''}`}>
      <div className="approval-title">
        <strong>{action.tool_name || action.action || 'Sensitive action'}</strong>
        <span>REQUIRES REVIEW</span>
      </div>
      <p className="approval-description">
        {typeof action.action_input === 'string'
          ? action.action_input
          : JSON.stringify(action.action_input || action.payload || {}, null, 2)}
      </p>
      {action.reason && <p className="approval-reason">{action.reason}</p>}
      <div className="approval-meta">
        {action.action_id && <span>Approval ID: {action.action_id}</span>}
        {action.created_at && <span>{formatDate(action.created_at)}</span>}
      </div>
      <div className="approval-buttons">
        <button className="approve-button" disabled={reviewing === action.action_id} onClick={() => onReview(action.action_id, 'approve')}>
          {reviewing === action.action_id ? 'Processing...' : '✓ Approve'}
        </button>
        <button className="reject-button" disabled={reviewing === action.action_id} onClick={() => onReview(action.action_id, 'reject')}>
          Reject
        </button>
      </div>
    </div>
  )
}

export default App