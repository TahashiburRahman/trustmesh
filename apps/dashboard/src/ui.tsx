import { FormEvent, useCallback, useEffect, useState } from 'react'

type Agent = { agent_id: string; name: string; owner: string; status: string; created_at: string }
type Grant = { policy_id: string; agent_id: string; resource: string; action: string; effect: string; expires_at: string | null; revoked: boolean }
type Event = { event_id: string; agent_id: string; timestamp: string; action: string; resource: string; decision: string; reason: string; correlation_id: string }
const apiBase = import.meta.env.VITE_TRUSTMESH_API ?? 'http://127.0.0.1:8000'

export function App() {
  const [token, setToken] = useState('')
  const [draftToken, setDraftToken] = useState('')
  const [agents, setAgents] = useState<Agent[]>([])
  const [grants, setGrants] = useState<Grant[]>([])
  const [events, setEvents] = useState<Event[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const call = useCallback(async (path: string, init: RequestInit = {}) => {
    const response = await fetch(`${apiBase}${path}`, { ...init, headers: {
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers,
    } })
    if (!response.ok) {
      const data = await response.json().catch(() => ({}))
      throw new Error(data.detail ?? `Request failed (${response.status})`)
    }
    return response.json()
  }, [token])

  const refresh = useCallback(async () => {
    if (!token) return
    setBusy(true); setError('')
    try {
      const [a, g, e] = await Promise.all([call('/v1/agents'), call('/v1/grants'), call('/v1/audit-events?limit=100')])
      setAgents(a); setGrants(g); setEvents(e)
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not load TRUSTMESH data.') }
    finally { setBusy(false) }
  }, [call, token])

  useEffect(() => { void refresh() }, [refresh])

  async function status(agent: Agent, next: string) {
    try { await call(`/v1/agents/${agent.agent_id}/status`, { method: 'PUT', body: JSON.stringify({ status: next }) }); setNotice(`${agent.name}: ${next.toLowerCase()}.`); await refresh() }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not update agent.') }
  }

  async function addGrant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const data = new FormData(event.currentTarget)
    try {
      await call('/v1/grants', { method: 'POST', body: JSON.stringify({ agent_id: data.get('agent_id'), resource: data.get('resource'), action: data.get('action'), effect: data.get('effect') }) })
      setNotice('Permission rule added.'); event.currentTarget.reset(); await refresh()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not add rule.') }
  }

  async function revoke(policyId: string) {
    try { await call(`/v1/grants/${policyId}`, { method: 'DELETE' }); setNotice('Permission rule revoked.'); await refresh() }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not revoke rule.') }
  }

  function connect(event: FormEvent) { event.preventDefault(); setToken(draftToken.trim()); setNotice(''); setError('') }

  return <main>
    <header><div><p className="eyebrow">TRUSTMESH / OPERATOR</p><h1>Security controls</h1><p className="sub">Manage agent status, access rules, and recorded decisions.</p></div><button onClick={() => void refresh()} disabled={!token || busy}>{busy ? 'Refreshing…' : 'Refresh data'}</button></header>
    <form className="connect" onSubmit={connect}><label htmlFor="operator-token">Operator token</label><input id="operator-token" type="password" autoComplete="off" value={draftToken} onChange={e => setDraftToken(e.target.value)} placeholder="Enter TRUSTMESH_ADMIN_TOKEN" required /><button>Connect</button><small>Kept in memory for this page session; it is not saved in browser storage.</small></form>
    {error && <p className="message error" role="alert">{error}</p>}{notice && <p className="message" role="status">{notice}</p>}
    {!token && <section className="empty">Connect with an operator token to load live backend data.</section>}
    {token && <>
      <section className="stats" aria-label="Overview"><article><span>Registered agents</span><strong>{agents.length}</strong></article><article><span>Active agents</span><strong>{agents.filter(a => a.status === 'ACTIVE').length}</strong></article><article><span>Permission rules</span><strong>{grants.filter(g => !g.revoked).length}</strong></article><article><span>Recent decisions</span><strong>{events.length}</strong></article></section>
      <section><div className="section-head"><div><h2>Registered agents</h2><p>New agents need operator activation before they can authenticate.</p></div></div><div className="table-wrap"><table><thead><tr><th>Agent</th><th>Owner</th><th>Status</th><th>Registered</th><th>Operator action</th></tr></thead><tbody>{agents.map(a => <tr key={a.agent_id}><td><strong>{a.name}</strong><small>{a.agent_id}</small></td><td>{a.owner}</td><td><span className={`badge ${a.status.toLowerCase()}`}>{a.status}</span></td><td>{new Date(a.created_at).toLocaleString()}</td><td>{a.status === 'PENDING' && <button onClick={() => void status(a, 'ACTIVE')}>Activate</button>}{a.status === 'ACTIVE' && <button className="quiet" onClick={() => void status(a, 'SUSPENDED')}>Suspend</button>}{a.status === 'SUSPENDED' && <button onClick={() => void status(a, 'ACTIVE')}>Reactivate</button>}</td></tr>)}{agents.length === 0 && <tr><td colSpan={5}>No agents registered.</td></tr>}</tbody></table></div></section>
      <section><div className="section-head"><div><h2>Permission rules</h2><p>Exact resource and action match. Deny wins conflicts; approval and deny never execute tools.</p></div></div><form className="grant-form" onSubmit={addGrant}><label>Agent<select name="agent_id" required>{agents.map(a => <option key={a.agent_id} value={a.agent_id}>{a.name} · {a.status}</option>)}</select></label><label>Resource<input name="resource" defaultValue="demo://welcome.txt" required /></label><label>Action<input name="action" defaultValue="read" required /></label><label>Effect<select name="effect"><option>ALLOW</option><option>DENY</option><option>REQUIRE_APPROVAL</option></select></label><button disabled={!agents.length}>Add rule</button></form><div className="table-wrap"><table><thead><tr><th>Agent ID</th><th>Resource</th><th>Action</th><th>Effect</th><th>Expiration</th><th></th></tr></thead><tbody>{grants.map(g => <tr key={g.policy_id}><td className="mono">{agents.find(a => a.agent_id === g.agent_id)?.name ?? g.agent_id}</td><td>{g.resource}</td><td>{g.action}</td><td><span className={`badge ${g.effect.toLowerCase()}`}>{g.effect}</span></td><td>{g.expires_at ? new Date(g.expires_at).toLocaleString() : 'No expiration'}</td><td>{!g.revoked && <button className="quiet" onClick={() => void revoke(g.policy_id)}>Revoke</button>}{g.revoked && 'Revoked'}</td></tr>)}{grants.length === 0 && <tr><td colSpan={6}>No permission rules.</td></tr>}</tbody></table></div></section>
      <section><div className="section-head"><div><h2>Security decisions</h2><p>Latest 100 recorded gateway decisions. Sensitive payloads are not shown.</p></div></div><div className="table-wrap"><table><thead><tr><th>Time</th><th>Agent</th><th>Request</th><th>Decision</th><th>Reason</th><th>Correlation ID</th></tr></thead><tbody>{events.map(e => <tr key={e.event_id}><td>{new Date(e.timestamp).toLocaleString()}</td><td>{agents.find(a => a.agent_id === e.agent_id)?.name ?? e.agent_id}</td><td>{e.action} · {e.resource}</td><td><span className={`badge ${e.decision.toLowerCase()}`}>{e.decision}</span></td><td>{e.reason}</td><td className="mono">{e.correlation_id}</td></tr>)}{events.length === 0 && <tr><td colSpan={6}>No gateway decisions recorded.</td></tr>}</tbody></table></div></section>
    </>}
    <footer>TRUSTMESH first iteration · synthetic protected resource · operator actions are enforced by the backend</footer>
  </main>
}
