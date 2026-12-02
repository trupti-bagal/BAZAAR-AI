import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiRequest } from "./api";
import type { AuthResponse, LoginPayload, RegisterPayload, Role, User } from "../types/api";

const TOKEN_KEY = "bazaar_ai_token";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  ready: boolean;
  login: (payload: LoginPayload) => Promise<AuthResponse>;
  register: (payload: RegisterPayload) => Promise<AuthResponse>;
  updateUser: (user: User) => void;
  logout: () => void;
  hasRole: (...roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const stored = localStorage.getItem(TOKEN_KEY);

    if (!stored) {
      setReady(true);
      return () => controller.abort();
    }

    apiRequest<User>("/auth/me", { token: stored, signal: controller.signal })
      .then((profile) => {
        setUser(profile);
        setToken(stored);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        localStorage.removeItem(TOKEN_KEY);
        setToken(null);
        setUser(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setReady(true);
      });

    return () => controller.abort();
  }, []);

  const persist = useCallback((response: AuthResponse) => {
    localStorage.setItem(TOKEN_KEY, response.access_token);
    setToken(response.access_token);
    setUser(response.user);
  }, []);

  const login = useCallback(
    async (payload: LoginPayload) => {
      const response = await apiRequest<AuthResponse>("/auth/login", {
        method: "POST",
        body: payload,
      });
      persist(response);
      return response;
    },
    [persist],
  );

  const register = useCallback(
    async (payload: RegisterPayload) => {
      const response = await apiRequest<AuthResponse>("/auth/register", {
        method: "POST",
        body: payload,
      });
      persist(response);
      return response;
    },
    [persist],
  );

  const updateUser = useCallback((next: User) => setUser(next), []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const hasRole = useCallback(
    (...roles: Role[]) => (user ? roles.includes(user.role) : false),
    [user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({ user, token, ready, login, register, updateUser, logout, hasRole }),
    [user, token, ready, login, register, updateUser, logout, hasRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

export function homeForRole(role: Role | undefined): string {
  if (role === "shopkeeper") return "/shop/dashboard";
  if (role === "admin") return "/admin/dashboard";
  return "/products";
}
