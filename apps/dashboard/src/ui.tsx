import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react'

type Agent = { agent_id: string; name: string; owner: string; status: string; created_at: string }
type AgentDetail = Agent & { description: string; capabilities: string[] }
type Grant = { policy_id: string; agent_id: string; resource: string; action: string; effect: string; expires_at: string | null; revoked: boolean }
type Event = { event_id: string; agent_id: string; timestamp: string; action: string; resource: string; decision: string; reason: string; correlation_id: string }
type Page = 'overview' | 'agents' | 'permissions' | 'audit' | 'agent-detail'

const configuredApi = import.meta.env.VITE_TRUSTMESH_API ?? (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')

async function apiRequest<T>(base: string, token: string, path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${base.replace(/\/+$/, '')}${path}`, {
    ...init,
    headers: {
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      Authorization: `Bearer ${token}`,
      ...init.headers,
    },
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(data.detail ?? `Request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf()) ? 'Unknown time' : date.toLocaleString()
}

function Badge({ value }: { value: string }) {
  return <span className={`badge badge-${value.toLowerCase()}`}>{value.replaceAll('_', ' ')}</span>
}

export function App() {
  const [page, setPage] = useState<Page>('overview')
  const [apiDraft, setApiDraft] = useState(configuredApi)
  const [apiBase, setApiBase] = useState('')
  const [tokenDraft, setTokenDraft] = useState('')
  const [operatorToken, setOperatorToken] = useState('')
  const [agents, setAgents] = useState<Agent[]>([])
  const [grants, setGrants] = useState<Grant[]>([])
  const [events, setEvents] = useState<Event[]>([])
  const [detail, setDetail] = useState<AgentDetail | null>(null)
  const [selectedAgentId, setSelectedAgentId] = useState('')
  const [decisionFilter, setDecisionFilter] = useState('ALL')
  const [auditSearch, setAuditSearch] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [connected, setConnected] = useState(false)

  const call = useCallback(<T,>(path: string, init: RequestInit = {}) =>
    apiRequest<T>(apiBase, operatorToken, path, init), [apiBase, operatorToken])

  const refresh = useCallback(async () => {
    if (!connected || !apiBase || !operatorToken) return
    setBusy(true)
    setError('')
    try {
      const [nextAgents, nextGrants, nextEvents] = await Promise.all([
        call<Agent[]>('/v1/agents'), call<Grant[]>('/v1/grants'), call<Event[]>('/v1/audit-events?limit=100'),
      ])
      setAgents(nextAgents)
      setGrants(nextGrants)
      setEvents(nextEvents)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not refresh TRUSTMESH data.')
    } finally {
      setBusy(false)
    }
  }, [apiBase, call, connected, operatorToken])

  useEffect(() => {
    if (page !== 'agent-detail' || !selectedAgentId || !connected) return
    let cancelled = false
    call<AgentDetail>(`/v1/agents/${selectedAgentId}`).then(value => {
      if (!cancelled) setDetail(value)
    }).catch(err => {
      if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load agent details.')
    })
    return () => { cancelled = true }
  }, [call, connected, page, selectedAgentId])

  async function connect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const base = apiDraft.trim().replace(/\/+$/, '')
    const nextToken = tokenDraft.trim()
    try {
      const parsed = new URL(base)
      if (!['http:', 'https:'].includes(parsed.protocol)) throw new Error('Use an HTTP or HTTPS API URL.')
      if (parsed.username || parsed.password || parsed.search || parsed.hash) throw new Error('The API URL cannot contain credentials, a query, or a fragment.')
      if (window.location.protocol === 'https:' && parsed.protocol !== 'https:') throw new Error('The hosted dashboard requires an HTTPS API URL.')
    } catch (err) {
      setError(err instanceof Error && err.message === 'Use an HTTP or HTTPS API URL.' ? err.message : 'Enter a valid backend API URL, such as https://api.example.com.')
      return
    }
    setBusy(true)
    setConnected(false)
    setAgents([]); setGrants([]); setEvents([]); setDetail(null)
    setError('')
    setNotice('')
    try {
      await fetch(`${base}/health/ready`).then(async response => {
        if (!response.ok) throw new Error(`Backend readiness check failed (${response.status}).`)
      })
      const [nextAgents, nextGrants, nextEvents] = await Promise.all([
        apiRequest<Agent[]>(base, nextToken, '/v1/agents'),
        apiRequest<Grant[]>(base, nextToken, '/v1/grants'),
        apiRequest<Event[]>(base, nextToken, '/v1/audit-events?limit=100'),
      ])
      setApiBase(base)
      setOperatorToken(nextToken)
      setAgents(nextAgents)
      setGrants(nextGrants)
      setEvents(nextEvents)
      setConnected(true)
      setNotice('Connected. Live TRUSTMESH data is loaded.')
      setPage('overview')
    } catch (err) {
      setConnected(false)
      setOperatorToken('')
      setError(err instanceof Error ? err.message : 'Could not connect to TRUSTMESH. Check the API URL, token, and CORS settings.')
    } finally {
      setBusy(false)
    }
  }

  function disconnect() {
    setConnected(false)
    setOperatorToken('')
    setTokenDraft('')
    setApiBase('')
    setAgents([]); setGrants([]); setEvents([]); setDetail(null)
    setNotice('Operator session cleared from page memory.')
    setError('')
  }

  async function changeStatus(agent: Agent, status: 'ACTIVE' | 'SUSPENDED' | 'REVOKED') {
    if (status === 'REVOKED' && !window.confirm(`Revoke ${agent.name}? This is permanent and their current credentials cannot be reactivated.`)) return
    try {
      await call(`/v1/agents/${agent.agent_id}/status`, { method: 'PUT', body: JSON.stringify({ status }) })
      setNotice(`${agent.name}: ${status.toLowerCase()}.`)
      await refresh()
      if (selectedAgentId === agent.agent_id) {
        const nextDetail = await call<AgentDetail>(`/v1/agents/${agent.agent_id}`)
        setDetail(nextDetail)
      }
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not update agent status.') }
  }

  async function addGrant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const expiration = String(data.get('expires_at') ?? '')
    const body: Record<string, string> = {
      agent_id: String(data.get('agent_id') ?? ''),
      resource: String(data.get('resource') ?? '').trim(),
      action: String(data.get('action') ?? '').trim(),
      effect: String(data.get('effect') ?? 'ALLOW'),
    }
    if (expiration) body.expires_at = new Date(expiration).toISOString()
    try {
      await call('/v1/grants', { method: 'POST', body: JSON.stringify(body) })
      setNotice('Permission rule added. It takes effect immediately.')
      form.reset()
      await refresh()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not add permission rule.') }
  }

  async function revokeGrant(grant: Grant) {
    if (!window.confirm(`Revoke the ${grant.effect.toLowerCase()} rule for ${grant.resource} / ${grant.action}?`)) return
    try {
      await call(`/v1/grants/${grant.policy_id}`, { method: 'DELETE' })
      setNotice('Permission rule revoked.')
      await refresh()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not revoke permission rule.') }
  }

  const filteredEvents = useMemo(() => events.filter(event => {
    const matchesDecision = decisionFilter === 'ALL' || event.decision === decisionFilter
    const term = auditSearch.trim().toLowerCase()
    const matchesSearch = !term || [event.agent_id, event.resource, event.action, event.reason, event.correlation_id]
      .some(value => value.toLowerCase().includes(term))
    return matchesDecision && matchesSearch
  }), [auditSearch, decisionFilter, events])

  const nav = [
    { id: 'overview' as const, label: 'Overview', mark: '01' },
    { id: 'agents' as const, label: 'Agents', mark: '02' },
    { id: 'permissions' as const, label: 'Permissions', mark: '03' },
    { id: 'audit' as const, label: 'Audit log', mark: '04' },
  ]

  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#overview" onClick={() => setPage('overview')} aria-label="TRUSTMESH overview">
        <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
        <span><strong>TRUSTMESH</strong><small>AGENT SECURITY</small></span>
      </a>
      <div className="side-label">CONTROL PLANE</div>
      <nav className="primary-nav" aria-label="Main navigation">
        {nav.map(item => <button key={item.id} className={page === item.id || (page === 'agent-detail' && item.id === 'agents') ? 'nav-item active' : 'nav-item'}
          aria-current={page === item.id ? 'page' : undefined} onClick={() => setPage(item.id)}>
          <span className="nav-mark">{item.mark}</span><span>{item.label}</span>
        </button>)}
      </nav>
      <div className="sidebar-bottom">
        <span className={connected ? 'connection-indicator online' : 'connection-indicator'} />
        <span><strong>{connected ? 'API connected' : 'API not connected'}</strong><small>{connected ? new URL(apiBase).host : 'Configure an endpoint to begin'}</small></span>
      </div>
    </aside>

    <div className="main-column">
      <header className="topbar">
        <div className="breadcrumb"><span>TRUSTMESH</span><b>/</b><strong>{page === 'agent-detail' ? 'AGENT DETAILS' : page.toUpperCase()}</strong></div>
        <div className="top-actions">
          <span className={connected ? 'status-pill online' : 'status-pill'}><i />{connected ? 'Connected' : 'Offline'}</span>
          {connected && <button className="button button-subtle button-small" onClick={() => void refresh()} disabled={busy}>{busy ? 'Refreshing…' : 'Refresh'}</button>}
        </div>
      </header>

      <main className="content">
        <section className="intro-row">
          <div><p className="kicker">OPERATOR CONSOLE <span>·</span> V0.1.0</p><h1>{page === 'overview' ? 'Security overview' : page === 'agents' ? 'Agent identities' : page === 'permissions' ? 'Permission rules' : page === 'audit' ? 'Security decisions' : 'Agent details'}</h1>
            <p className="intro-copy">{page === 'overview' ? 'A clear view of who can act, what they can access, and what the gateway decided.' : page === 'agents' ? 'Review registered identities and control their credential lifecycle.' : page === 'permissions' ? 'Grant the smallest resource and action scope each agent needs.' : page === 'audit' ? 'Trace gateway decisions and understand why an action was allowed or blocked.' : 'Inspect identity metadata and control this agent’s status.'}</p></div>
          <div className="hero-code" aria-hidden="true"><span>POLICY</span><b>→</b><span>DECISION</span><b>→</b><span>TOOL</span></div>
        </section>

        <section className="connection-panel" aria-label="Backend connection">
          <div className="connection-copy"><div className="connection-icon" aria-hidden="true">API</div><div><strong>{connected ? 'Backend connection' : 'Connect to your TRUSTMESH API'}</strong><p>{connected ? `Connected to ${apiBase}. Your operator token stays in this tab’s memory.` : configuredApi ? 'The API URL was set at build time. Enter an operator token to load live data.' : 'GitHub Pages serves this dashboard. Enter the URL of a separately hosted API to load live data.'}</p></div></div>
          <form className="connection-form" onSubmit={connect}>
            <label><span>API base URL</span><input type="url" value={apiDraft} onChange={event => setApiDraft(event.target.value)} placeholder="https://api.example.com" required aria-describedby="api-url-hint" /></label>
            <label><span>Operator token</span><input type="password" value={tokenDraft} onChange={event => setTokenDraft(event.target.value)} placeholder="Paste operator token" autoComplete="off" required /></label>
            {connected ? <button type="button" className="button button-subtle" onClick={disconnect}>Disconnect</button> : <button className="button button-primary" disabled={busy}>{busy ? 'Connecting…' : 'Connect'}</button>}
            <small id="api-url-hint">Token is kept in page memory only. The API must allow this site in its CORS settings.</small>
          </form>
        </section>

        {error && <div className="notice notice-error" role="alert"><strong>Connection or request failed</strong><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError('')}>×</button></div>}
        {notice && !error && <div className="notice notice-success" role="status"><span>{notice}</span><button aria-label="Dismiss notice" onClick={() => setNotice('')}>×</button></div>}

        {!connected && <section className="welcome-panel"><div className="welcome-icon" aria-hidden="true">TM</div><div><p className="kicker">READY WHEN YOU ARE</p><h2>Connect the control plane</h2><p>The dashboard never invents agent, permission, or decision data. Connect to a running TRUSTMESH API to see its live state.</p></div><div className="welcome-steps"><span><b>1</b> Start API</span><span><b>2</b> Enter endpoint</span><span><b>3</b> Authenticate</span></div></section>}

        {connected && page === 'overview' && <Overview agents={agents} grants={grants} events={events} openPage={setPage} openAgent={id => { setSelectedAgentId(id); setDetail(null); setPage('agent-detail') }} />}
        {connected && page === 'agents' && <Agents agents={agents} onOpen={id => { setSelectedAgentId(id); setDetail(null); setPage('agent-detail') }} onStatus={changeStatus} />}
        {connected && page === 'agent-detail' && <AgentDetails agent={detail} onBack={() => setPage('agents')} onStatus={changeStatus} />}
        {connected && page === 'permissions' && <Permissions agents={agents} grants={grants} onAdd={addGrant} onRevoke={revokeGrant} />}
        {connected && page === 'audit' && <Audit events={filteredEvents} decision={decisionFilter} setDecision={setDecisionFilter} search={auditSearch} setSearch={setAuditSearch} agents={agents} />}

        <footer className="page-footer"><span>TRUSTMESH <b>·</b> FIRST RELEASE</span><a href="https://github.com/TahashiburRahman/trustmesh" target="_blank" rel="noreferrer">Source on GitHub <span aria-hidden="true">↗</span></a></footer>
      </main>
    </div>
  </div>
}

function Overview({ agents, grants, events, openPage, openAgent }: {
  agents: Agent[]; grants: Grant[]; events: Event[]; openPage: (page: Page) => void; openAgent: (id: string) => void
}) {
  const active = agents.filter(agent => agent.status === 'ACTIVE').length
  const pending = agents.filter(agent => agent.status === 'PENDING').length
  return <>
    <div className="metric-grid">
      <Metric label="Registered agents" value={agents.length} note={`${active} active`} index="01" />
      <Metric label="Pending review" value={pending} note={pending ? 'Operator action needed' : 'No agents waiting'} index="02" highlight={pending > 0} />
      <Metric label="Active permission rules" value={grants.filter(grant => !grant.revoked).length} note="Exact resource + action" index="03" />
      <Metric label="Recent decisions" value={events.length} note="Latest 100 gateway events" index="04" />
    </div>
    <div className="overview-grid">
      <section className="panel"><div className="panel-heading"><div><p className="kicker">LIVE ACTIVITY</p><h2>Recent decisions</h2></div><button className="text-link" onClick={() => openPage('audit')}>View audit log <span>→</span></button></div>
        {events.length ? <div className="event-list">{events.slice(0, 6).map(event => <button className="event-row" key={event.event_id} onClick={() => openPage('audit')}><span className={`event-glyph ${event.decision.toLowerCase()}`}>{event.decision === 'ALLOW' ? 'A' : event.decision === 'DENY' ? 'D' : 'H'}</span><span className="event-main"><strong>{event.action}<i>·</i>{event.resource}</strong><small>{agents.find(agent => agent.agent_id === event.agent_id)?.name ?? event.agent_id}</small></span><Badge value={event.decision} /><time>{formatDate(event.timestamp)}</time></button>)}</div> : <Empty title="No decisions yet" body="Gateway decisions will appear here after an agent makes a protected request." />}
      </section>
      <section className="panel agent-panel"><div className="panel-heading"><div><p className="kicker">IDENTITIES</p><h2>Agents to review</h2></div><button className="text-link" onClick={() => openPage('agents')}>All agents <span>→</span></button></div>
        {pending ? agents.filter(agent => agent.status === 'PENDING').slice(0, 5).map(agent => <button className="pending-row" key={agent.agent_id} onClick={() => openAgent(agent.agent_id)}><span className="agent-avatar">{agent.name.slice(0, 1).toUpperCase()}</span><span><strong>{agent.name}</strong><small>{agent.owner}</small></span><Badge value="PENDING" /><b>→</b></button>) : <Empty title="Nothing waiting" body="New identities begin pending until an operator reviews them." />}
      </section>
    </div>
    <section className="principle-strip"><span className="principle-mark">0</span><div><p className="kicker">DEFAULT POLICY</p><strong>No matching grant means access is denied.</strong><p>Deny rules override approval, and approval overrides allow. The gateway checks policy before the protected operation.</p></div><button className="button button-subtle" onClick={() => openPage('permissions')}>Review permissions</button></section>
  </>
}

function Metric({ label, value, note, index, highlight = false }: { label: string; value: number; note: string; index: string; highlight?: boolean }) {
  return <article className={highlight ? 'metric-card metric-highlight' : 'metric-card'}><div className="metric-top"><span>{label}</span><small>{index}</small></div><strong>{value}</strong><p>{note}</p></article>
}

function Agents({ agents, onOpen, onStatus }: { agents: Agent[]; onOpen: (id: string) => void; onStatus: (agent: Agent, status: 'ACTIVE' | 'SUSPENDED' | 'REVOKED') => void }) {
  return <section className="panel"><div className="panel-heading"><div><p className="kicker">IDENTITY REGISTRY</p><h2>Registered agents <span className="count">{agents.length}</span></h2></div><p className="table-note">Declared capabilities do not grant permissions.</p></div>
    {agents.length ? <div className="table-wrap"><table><thead><tr><th>Agent</th><th>Owner</th><th>Status</th><th>Registered</th><th>Actions</th></tr></thead><tbody>{agents.map(agent => <tr key={agent.agent_id}><td><button className="agent-link" onClick={() => onOpen(agent.agent_id)}>{agent.name}<small>{agent.agent_id}</small></button></td><td>{agent.owner}</td><td><Badge value={agent.status} /></td><td>{formatDate(agent.created_at)}</td><td><div className="row-actions">{agent.status === 'PENDING' && <button className="button button-small button-primary" onClick={() => onStatus(agent, 'ACTIVE')}>Activate</button>}{agent.status === 'ACTIVE' && <button className="button button-small button-subtle" onClick={() => onStatus(agent, 'SUSPENDED')}>Suspend</button>}{agent.status === 'SUSPENDED' && <button className="button button-small button-subtle" onClick={() => onStatus(agent, 'ACTIVE')}>Reactivate</button>}{agent.status !== 'REVOKED' && <button className="button button-small button-danger-quiet" onClick={() => onStatus(agent, 'REVOKED')}>Revoke</button>}</div></td></tr>)}</tbody></table></div> : <Empty title="No agents registered" body="Agents appear here after they register a public key with the TRUSTMESH API." />}
  </section>
}

function AgentDetails({ agent, onBack, onStatus }: { agent: AgentDetail | null; onBack: () => void; onStatus: (agent: Agent, status: 'ACTIVE' | 'SUSPENDED' | 'REVOKED') => void }) {
  if (!agent) return <section className="panel"><Empty title="Loading agent details" body="The detail record is being fetched from the backend." /></section>
  return <section className="panel detail-panel"><button className="text-link back-link" onClick={onBack}>← Back to agents</button><div className="detail-title"><div className="agent-avatar large">{agent.name.slice(0, 1).toUpperCase()}</div><div><p className="kicker">REGISTERED IDENTITY</p><h2>{agent.name}</h2><p>{agent.owner}</p></div><Badge value={agent.status} /></div><dl className="detail-grid"><div><dt>Agent ID</dt><dd className="mono">{agent.agent_id}</dd></div><div><dt>Registered</dt><dd>{formatDate(agent.created_at)}</dd></div><div><dt>Description</dt><dd>{agent.description || 'No description provided.'}</dd></div><div><dt>Declared capabilities</dt><dd>{agent.capabilities.length ? agent.capabilities.join(', ') : 'None declared'}</dd></div></dl><div className="detail-actions">{agent.status === 'PENDING' && <button className="button button-primary" onClick={() => onStatus(agent, 'ACTIVE')}>Activate agent</button>}{agent.status === 'ACTIVE' && <button className="button button-subtle" onClick={() => onStatus(agent, 'SUSPENDED')}>Suspend agent</button>}{agent.status === 'SUSPENDED' && <button className="button button-primary" onClick={() => onStatus(agent, 'ACTIVE')}>Reactivate agent</button>}{agent.status !== 'REVOKED' && <button className="button button-danger-quiet" onClick={() => onStatus(agent, 'REVOKED')}>Revoke credentials</button>}</div></section>
}

function Permissions({ agents, grants, onAdd, onRevoke }: { agents: Agent[]; grants: Grant[]; onAdd: (event: FormEvent<HTMLFormElement>) => void; onRevoke: (grant: Grant) => void }) {
  return <>
    <section className="panel"><div className="panel-heading"><div><p className="kicker">OPERATOR ACTION</p><h2>Create a permission rule</h2></div><p className="table-note">Agents cannot grant themselves access.</p></div>
      <form className="grant-form" onSubmit={onAdd}><label><span>Agent</span><select name="agent_id" required defaultValue="" disabled={!agents.length}><option value="" disabled>Select an agent</option>{agents.map(agent => <option key={agent.agent_id} value={agent.agent_id}>{agent.name} — {agent.status}</option>)}</select></label><label><span>Resource</span><input name="resource" defaultValue="demo://welcome.txt" maxLength={256} required /></label><label><span>Action</span><input name="action" defaultValue="read" maxLength={64} required /></label><label><span>Decision</span><select name="effect" defaultValue="ALLOW"><option>ALLOW</option><option>DENY</option><option>REQUIRE_APPROVAL</option></select></label><label><span>Expires <em>optional</em></span><input name="expires_at" type="datetime-local" /></label><button className="button button-primary" disabled={!agents.length}>Add rule</button></form>
    </section>
    <section className="panel"><div className="panel-heading"><div><p className="kicker">CURRENT POLICY</p><h2>Permission rules <span className="count">{grants.length}</span></h2></div><p className="table-note">Precedence: deny → approval → allow. Expired and revoked rules do not match.</p></div>
      {grants.length ? <div className="table-wrap"><table><thead><tr><th>Agent</th><th>Resource</th><th>Action</th><th>Effect</th><th>Expiry</th><th>Status</th><th /></tr></thead><tbody>{grants.map(grant => <tr key={grant.policy_id}><td>{agents.find(agent => agent.agent_id === grant.agent_id)?.name ?? grant.agent_id}</td><td className="mono">{grant.resource}</td><td>{grant.action}</td><td><Badge value={grant.effect} /></td><td>{grant.expires_at ? formatDate(grant.expires_at) : 'No expiry'}</td><td>{grant.revoked ? <Badge value="REVOKED" /> : <Badge value="ACTIVE" />}</td><td>{!grant.revoked && <button className="button button-small button-danger-quiet" onClick={() => onRevoke(grant)}>Revoke</button>}</td></tr>)}</tbody></table></div> : <Empty title="No permission rules" body="Without a matching rule, every protected request is denied." />}
    </section>
  </>
}

function Audit({ events, decision, setDecision, search, setSearch, agents }: { events: Event[]; decision: string; setDecision: (value: string) => void; search: string; setSearch: (value: string) => void; agents: Agent[] }) {
  return <section className="panel"><div className="panel-heading"><div><p className="kicker">DECISION HISTORY</p><h2>Security decisions <span className="count">{events.length}</span></h2></div><p className="table-note">Latest 100 events. Payloads and credentials are not stored here.</p></div>
    <div className="audit-filters"><label><span>Decision</span><select value={decision} onChange={event => setDecision(event.target.value)}><option value="ALL">All decisions</option><option>ALLOW</option><option>DENY</option><option>REQUIRE_APPROVAL</option></select></label><label className="search-field"><span>Search event details</span><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Agent, resource, action, reason, correlation ID" /></label><span className="result-count">{events.length} shown</span></div>
    {events.length ? <div className="table-wrap"><table><thead><tr><th>Timestamp</th><th>Agent</th><th>Requested operation</th><th>Decision</th><th>Reason</th><th>Correlation</th></tr></thead><tbody>{events.map(event => <tr key={event.event_id}><td>{formatDate(event.timestamp)}</td><td>{agents.find(agent => agent.agent_id === event.agent_id)?.name ?? event.agent_id}</td><td><strong>{event.action}</strong><small className="mono">{event.resource}</small></td><td><Badge value={event.decision} /></td><td>{event.reason}</td><td className="mono">{event.correlation_id}</td></tr>)}</tbody></table></div> : <Empty title="No matching decisions" body={search || decision !== 'ALL' ? 'Change or clear the filters to see more results.' : 'Gateway decisions will appear here after a protected request.'} />}
  </section>
}

function Empty({ title, body }: { title: string; body: string }) {
  return <div className="empty-state"><span className="empty-line" aria-hidden="true" /><div><strong>{title}</strong><p>{body}</p></div></div>
}
