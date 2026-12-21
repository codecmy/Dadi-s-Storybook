import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { Amplify } from 'aws-amplify';
import { fetchAuthSession, getCurrentUser, signOut } from 'aws-amplify/auth';
import { config } from '../lib/config';

if (config.cognitoUserPoolId && config.cognitoAppClientId) {
  Amplify.configure({
    Auth: {
      Cognito: {
        userPoolId: config.cognitoUserPoolId,
        userPoolClientId: config.cognitoAppClientId,
      },
    },
  });
}

interface AuthContextValue {
  isConfigured: boolean;
  isLoading: boolean;
  isAuthenticated: boolean;
  email: string;
  refreshSession: () => Promise<void>;
  logout: () => Promise<void>;
  getAccessToken: () => Promise<string | undefined>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isLoading, setIsLoading] = useState(true);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [email, setEmail] = useState('');

  const isConfigured = Boolean(config.cognitoUserPoolId && config.cognitoAppClientId);

  const refreshSession = async () => {
    if (!isConfigured) {
      setIsAuthenticated(false);
      setIsLoading(false);
      return;
    }
    try {
      const user = await getCurrentUser();
      setEmail(typeof user.signInDetails?.loginId === 'string' ? user.signInDetails.loginId : '');
      setIsAuthenticated(true);
    } catch {
      setIsAuthenticated(false);
      setEmail('');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void refreshSession();
  }, []);

  const logout = async () => {
    await signOut();
    setIsAuthenticated(false);
    setEmail('');
  };

  const getAccessToken = async () => {
    if (!isConfigured) return undefined;
    const session = await fetchAuthSession();
    return session.tokens?.accessToken?.toString();
  };

  return (
    <AuthContext.Provider value={{ isConfigured, isLoading, isAuthenticated, email, refreshSession, logout, getAccessToken }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
