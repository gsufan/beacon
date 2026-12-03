import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ApiError } from "../lib/api";
import { hub, roleList, type InstanceStatus } from "../lib/hub";
import { getRenewableSession, getSession, setSession, type SessionUser, type StoredSession } from "../lib/session";

type Mode = "loading" | "team" | "standalone";

interface AuthContextValue {
  mode: Mode;
  edition: string;
  instance: InstanceStatus | null;
  user: SessionUser | null;
  licenseExpired: boolean;
  hubOffline: boolean; // the Hub does not answer: the current session keeps working for a few hours
  signIn: (s: StoredSession) => void;
  signOut: () => void;
  refresh: () => Promise<void>;
  reloadStatus: () => Promise<void>;
  // Team mode: what the person may do. In standalone mode everything is allowed (the instance is not shared).
  isAdmin: boolean;
  roleIn: (projectId: string | null) => string | null;
  rolesIn: (projectId: string | null) => string[];
}

const AuthContext = createContext<AuthContextValue | null>(null);
// Sessions last 15 minutes; they are renewed before that while the page is open.
const REFRESH_MS = 10 * 60 * 1000;

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [mode, setMode] = useState<Mode>("loading");
  const [edition, setEdition] = useState("desarrollo");
  const [instance, setInstance] = useState<InstanceStatus | null>(null);
  const [user, setUser] = useState<SessionUser | null>(() => getRenewableSession()?.user ?? null);
  const [licenseExpired, setLicenseExpired] = useState(false);
  const [hubOffline, setHubOffline] = useState(false);

  const signIn = useCallback((s: StoredSession) => {
    setSession(s);
    setUser(s.user);
    setLicenseExpired(false);
  }, []);

  const signOut = useCallback(() => {
    setSession(null);
    setUser(null);
  }, []);

  const refresh = useCallback(async () => {
    if (!getRenewableSession()) return;
    try {
      const s = await hub.refresh();
      setSession(s); // keeps the license warning: a refresh does not renew an expired license
      setUser(s.user);
      setHubOffline(false);
    } catch (e) {
      if (e instanceof ApiError && e.hubOffline) {
        setHubOffline(true); // Beacon Local keeps accepting this session while the Hub is down
        return;
      }
      setSession(null); // deactivated, or the grace window passed: back to the login screen
      setUser(null);
    }
  }, []);

  const reloadStatus = useCallback(async () => {
    try {
      const s = await hub.status();
      setEdition(s.edition ?? "desarrollo");
      setInstance(s.instance ?? null);
      if (s.mode === "team" && !getSession() && getRenewableSession()) await refresh(); // renew before any request
      setMode(s.mode);
    } catch {
      setMode("standalone");
    }
  }, [refresh]);

  useEffect(() => {
    reloadStatus();
  }, [reloadStatus]);

  useEffect(() => {
    if (mode !== "team") return;
    refresh(); // roles and plan may have changed since the last login
    const id = window.setInterval(refresh, REFRESH_MS);
    const expired = () => signOut();
    const noLicense = () => setLicenseExpired(true);
    window.addEventListener("beacon:session-expired", expired);
    window.addEventListener("beacon:license-expired", noLicense);
    return () => {
      window.clearInterval(id);
      window.removeEventListener("beacon:session-expired", expired);
      window.removeEventListener("beacon:license-expired", noLicense);
    };
  }, [mode, refresh, signOut]);

  const team = mode === "team";
  const isAdmin = !team || Boolean(user?.admin);
  const roleIn = (projectId: string | null) => {
    if (!team) return "admin";
    if (user?.admin) return "admin";
    return rolesIn(projectId)[0] ?? null;
  };
  // Every role of the person in the project: roles work like tags and their permissions add up.
  function rolesIn(projectId: string | null): string[] {
    if (!team || user?.admin) return ["admin"];
    return projectId ? roleList(user?.roles[projectId]) : [];
  }

  return (
    <AuthContext.Provider
      value={{ mode, edition, instance, user, licenseExpired, hubOffline, signIn, signOut, refresh, reloadStatus, isAdmin, roleIn, rolesIn }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return ctx;
}

export function canSync(roles: string[] | string | null) {
  return roleList(roles).some((r) => r === "admin" || r === "product_owner" || r === "scrum_master");
}
