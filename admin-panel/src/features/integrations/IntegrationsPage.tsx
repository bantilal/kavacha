import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { AssistProviderInfo, MdmProviderInfo } from '../../types';

export default function IntegrationsPage() {
  const assistQ = useQuery({
    queryKey: ['assist-provider-info'],
    queryFn: async () => (await api.get<{ provider: AssistProviderInfo }>('/admin/remote-assist/sessions/')).data.provider,
  });
  const mdmQ = useQuery({
    queryKey: ['mdm-provider-info'],
    queryFn: async () => (await api.get<{ provider: MdmProviderInfo }>('/admin/mdm/devices/')).data.provider,
  });
  const rows = [
    { area: 'MDM / device commands', mode: mdmQ.data?.real_actions ? 'REAL' : 'MOCK provider',
      detail: mdmQ.data?.note || 'Loading provider status…', needed: 'Google Cloud project, AMAPI enterprise and service-account credentials (outside repo)' },
    { area: 'Android Management API', mode: 'MOCK provider', detail: 'Stub class only; no AMAPI call is made.', needed: 'Vendor choice before implementation' },
    { area: 'In-app update signing', mode: 'LOCAL', detail: 'Ed25519 metadata signature is optional; SHA-256 APK check is enforced on device.', needed: 'PEM key path outside repo for signed metadata' },
    { area: 'Push notifications (FCM)', mode: 'MOCK provider', detail: 'Host skips token registration when unconfigured; backend backend=log.', needed: 'Firebase project + service account' },
    { area: 'Private APK storage', mode: 'LOCAL', detail: 'Local signed URLs in development; no S3/R2 call is made.', needed: 'S3/R2 bucket and credentials for production' },
    { area: 'Remote assist signaling', mode: assistQ.data?.real_media ? 'REAL' : 'MOCK provider',
      detail: assistQ.data?.note || 'Loading provider status…', needed: 'LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET' },
    { area: 'Data export / deletion', mode: 'REAL', detail: 'Server-side export JSON and sample deletion; audit history is append-only.', needed: 'Legal approval of retention schedule before pilot' },
  ];

  return <div className="page">
    <h1 className="page-title">Integrations</h1>
    <p className="page-sub">No external vendor is contacted from this deployment. MOCK provider rows perform local, auditable work only.</p>
    <div className="card">
      {mdmQ.error && <div className="banner banner-warn" role="alert" style={{ margin: 12 }}>Could not load MDM provider status.</div>}
      <table className="table"><thead><tr><th>Area</th><th>Mode</th><th>Current behaviour</th><th>Needed for REAL</th></tr></thead><tbody>
        {rows.map(r => <tr key={r.area}>
          <td>{r.area}</td>
          <td><span className={`badge ${r.mode === 'REAL' ? 'badge-active' : r.mode === 'LOCAL' ? 'badge-pending' : 'badge-suspended'}`}>{r.mode}</span></td>
          <td className="muted">{r.detail}</td><td className="muted">{r.needed}</td>
        </tr>)}
      </tbody></table>
    </div>
  </div>;
}
