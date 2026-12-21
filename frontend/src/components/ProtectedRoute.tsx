import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthProvider';
import { Loader } from './Loader';

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const location = useLocation();

  if (auth.isLoading) return <section className="center-state"><Loader label="Checking your account..." /></section>;
  if (!auth.isConfigured) return <Navigate to="/login" replace state={{ returnTo: location.pathname }} />;
  if (!auth.isAuthenticated) return <Navigate to="/login" replace state={{ returnTo: location.pathname }} />;
  return <>{children}</>;
}
