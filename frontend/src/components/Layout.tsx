import { Link, Outlet } from 'react-router-dom';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthProvider';

export function Layout() {
  const auth = useAuth();
  const navigate = useNavigate();
  const logout = async () => {
    await auth.logout();
    navigate('/login', { replace: true });
  };
  return (
    <div className="app-shell">
      <header className="site-header">
        <Link className="brand" to="/" aria-label="Kahaani Wala Winter home">
          <span className="brand-mark" aria-hidden="true">KW</span>
          <span>Kahaani Wala Winter</span>
        </Link>
        {auth.isConfigured && (
          auth.isAuthenticated
            ? <div className="account-menu"><span>{auth.email || 'My account'}</span><button type="button" onClick={logout}>Sign out</button></div>
            : <Link className="header-login" to="/login">Sign in</Link>
        )}
      </header>
      <main><Outlet /></main>
    </div>
  );
}
