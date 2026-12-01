import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import type { PilotRoles } from '../../types';

export default function RolesPage() {
  const rolesQ = useQuery({
    queryKey: ['pilot-roles'],
    queryFn: async () => (await api.get<PilotRoles>('/admin/pilot/roles/')).data,
  });

  return <div className="page">
    <h1 className="page-title">Roles</h1>
    <p className="page-sub">Real role counts and permission boundaries. Roles are assigned by an administrator or identity provider; this page cannot change them.</p>

    {rolesQ.isLoading && <div className="card" style={{ padding: 24 }}>Loading roles…</div>}
    {rolesQ.error && <div className="card" style={{ padding: 24, color: 'var(--danger)' }}>Failed to load roles. You may not have permission.</div>}
    {rolesQ.data && <>
      <div className="banner banner-ok" role="status">Signed in as <strong>{rolesQ.data.current_user.email}</strong> ({rolesQ.data.current_user.role}) · {rolesQ.data.total_users} users total</div>
      <div className="card" style={{ marginTop: 12 }}>
        {rolesQ.data.roles.length === 0 && <div className="muted" style={{ padding: 24 }}>No roles configured.</div>}
        <table className="table"><thead><tr><th>Role</th><th>Users</th><th>Admin actions</th><th>Active-device re-enrol</th><th>Boundary</th></tr></thead><tbody>
          {rolesQ.data.roles.map(role => <tr key={role.role}>
            <td><strong>{role.label}</strong><div className="muted" style={{ fontSize: 11 }}>{role.role}</div></td>
            <td>{role.user_count}</td>
            <td><span className={`badge ${role.can_manage ? 'badge-active' : 'badge-suspended'}`}>{role.can_manage ? 'Allowed' : 'Read only'}</span></td>
            <td><span className={`badge ${role.can_reenrol ? 'badge-pending' : 'badge-suspended'}`}>{role.can_reenrol ? 'SUPER_ADMIN only' : 'Blocked'}</span></td>
            <td className="muted">{role.description}</td>
          </tr>)}
        </tbody></table>
      </div>
      <p className="muted" style={{ fontSize: 12, marginTop: 12 }}>{rolesQ.data.note}</p>
    </>}
  </div>;
}
