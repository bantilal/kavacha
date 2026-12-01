import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api } from '../../services/api';
import type { PilotCheck, PilotReadiness } from '../../types';

const badgeClass = (status: PilotCheck['status']) =>
  status === 'PASS' ? 'badge-active' : status === 'FAIL' ? 'badge-suspended' : 'badge-pending';

const manualChecks = [
  { phase: 'P3', check: 'Invite → OTP → key → admin approval → device token claim', expected: 'No raw OTP/token in logs; revoked user gets no token.' },
  { phase: 'P4', check: 'Heartbeat, offline badge, live toast, polling fallback', expected: 'Device cannot report VERIFIED/ACTIVE; toast reconnects.' },
  { phase: 'P6', check: 'Updates → dialog → Android installer confirmation', expected: 'SHA mismatch never opens installer; revoked device gets 403.' },
  { phase: 'P5', check: 'Privacy config, BYOD pause, approved-app usage', expected: 'Pause blocks heartbeat; only approved work apps appear.' },
  { phase: 'P7', check: 'MOCK MDM typed confirmation and BYOD blocking', expected: 'BYOD has no destructive actions; command history is append-only.' },
  { phase: 'P8', check: 'Remote assist consent, indicator, Stop', expected: 'No recording; CONTROL blocked until accessibility opt-in; Stop always works.' },
  { phase: 'P9', check: 'Readiness, re-enrol, audit CSV', expected: 'No FAIL checks; re-enrol revokes old credentials; export is audited.' },
];

export default function PilotReadinessPage() {
  const readinessQ = useQuery({
    queryKey: ['pilot-readiness'],
    queryFn: async () => (await api.get<PilotReadiness>('/admin/pilot/readiness/')).data,
    refetchInterval: 30000,
  });

  return <div className="page">
    <h1 className="page-title">Pilot readiness</h1>
    <p className="page-sub">Live, non-sensitive configuration facts. This page never displays secret values, device identifiers or employee personal data. MOCK pilot readiness is separate from REAL vendor readiness.</p>

    {readinessQ.isLoading && <div className="card" style={{ padding: 24 }}>Checking deployment…</div>}
    {readinessQ.error && <div className="card" style={{ padding: 24, color: 'var(--danger)' }}>
      Failed to load readiness. <button className="btn" onClick={() => void readinessQ.refetch()}>Retry</button>
    </div>}
    {readinessQ.data && <>
      <div className={`banner ${readinessQ.data.overall === 'FAIL' ? 'banner-warn' : 'banner-ok'}`} role="status">
        Overall: <strong>{readinessQ.data.overall}</strong> · MOCK pilot: <strong>{readinessQ.data.mock_pilot_ready ? 'READY' : 'BLOCKED'}</strong> · REAL vendors: <strong>{readinessQ.data.real_vendor_ready ? 'READY' : 'NOT READY'}</strong>
      </div>
      <p className="muted" style={{ fontSize: 12 }}>{readinessQ.data.note}</p>

      <div className="card" style={{ marginTop: 12 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Live checks</strong></div>
        <table className="table"><thead><tr><th>Check</th><th>Status</th><th>Detail</th></tr></thead><tbody>
          {readinessQ.data.checks.map(check => <tr key={check.id}>
            <td>{check.label}<div className="muted" style={{ fontSize: 11 }}>{check.id}</div></td>
            <td><span className={`badge ${badgeClass(check.status)}`}>{check.status}</span></td>
            <td className="muted">{check.detail}</td>
          </tr>)}
        </tbody></table>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Active policies</strong></div>
        <div style={{ padding: 12 }} className="muted">
          {Object.entries(readinessQ.data.policies).map(([key, value]) => <div key={key} style={{ fontSize: 12 }}>
            <code>{key}</code>: {String(value)}
          </div>)}
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>External dependencies still needed for REAL</strong></div>
        <ul style={{ padding: '12px 24px', margin: 0 }} className="muted">
          {readinessQ.data.external_dependencies_pending.map(item => <li key={item} style={{ fontSize: 12, marginBottom: 4 }}>{item}</li>)}
        </ul>
        <div style={{ padding: 12 }}><Link className="btn" to="/integrations">Open integrations table</Link></div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <div style={{ padding: 12, borderBottom: '1px solid var(--line)' }}><strong>Emulator checklist (summary)</strong></div>
        <table className="table"><thead><tr><th>Phase</th><th>Manual check</th><th>Expected</th></tr></thead><tbody>
          {manualChecks.map(item => <tr key={`${item.phase}-${item.check}`}>
            <td>{item.phase}</td><td>{item.check}</td><td className="muted">{item.expected}</td>
          </tr>)}
        </tbody></table>
        <div style={{ padding: 12 }} className="muted">The full grouped checklist is in <code>docs/setup/EMULATOR_CHECKLIST.md</code>.</div>
      </div>
    </>}
  </div>;
}
