import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from './auth';
export function ProtectedRoute({ roles }: { roles?: string[] }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="page">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <div className="page"><div className="card" style={{padding:24}}>403 - Not authorized for this page.</div></div>;
  return <Outlet />;
}
