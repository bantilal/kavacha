import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../../app/auth';
import './login.css';

export default function LoginPage() {
  const { user, login } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  if (user) return <Navigate to="/overview" replace />;
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setError(''); setLoading(true);
    try { await login(email, password); nav('/overview'); }
    catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail || 'Login failed.');
    }
    finally { setLoading(false); }
  };
  return <div className="login-wrap">
    <div className="login-left"><div className="login-brand"><div className="brand-mark">K</div><span>Kavach</span></div>
      <h1>Managed devices,<br/>with consent.</h1>
      <p>Register employees, distribute the app securely, verify devices and keep every action auditable.</p>
      <ul><li>Invitation-based secure enrollment</li><li>Device key verification</li><li>Append-only audit trail</li></ul>
    </div>
    <div className="login-right"><form className="login-card card" onSubmit={submit}>
      <h2>Welcome back</h2><p className="muted">Sign in to the admin portal.</p>
      {error && <div className="login-error">{error}</div>}
      <div className="field"><label className="label">Work email</label><input className="input" type="email" value={email} onChange={e=>setEmail(e.target.value)} required /></div>
      <div className="field"><label className="label">Password</label><input className="input" type="password" value={password} onChange={e=>setPassword(e.target.value)} required /></div>
      <div className="row" style={{justifyContent:'space-between', marginBottom:16}}><label className="muted" style={{fontSize:12}}><input type="checkbox" /> Keep me signed in</label><span className="muted" style={{fontSize:12}}>Forgot password? (Phase 1+)</span></div>
      <button className="btn btn-primary" style={{width:'100%'}} disabled={loading}>{loading?'Signing in...':'Sign in'}</button>
      <p className="muted" style={{fontSize:12, marginTop:14}}>Two-step verification is planned. Phase 1 uses password + JWT.</p>
    </form></div>
  </div>;
}
