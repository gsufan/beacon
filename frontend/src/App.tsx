import { Briefcase, Bug, FileText, KanbanSquare, Footprints, LayoutDashboard, LogOut, MessageSquare, Settings as SettingsIcon, Users } from "lucide-react";
import { Navigate, NavLink, Route, Routes, useLocation } from "react-router";
import { AuthProvider, useAuth } from "./components/AuthProvider";
import { LanguageProvider, LanguageSelector, useLanguage } from "./components/LanguageSelector";
import { ProjectProvider, ProjectSelector, useChunkCount, useProject } from "./components/ProjectSelector";
import ThemeToggle from "./components/ThemeToggle";
import { Avatar } from "./components/Colorful";
import { isCollaborator, roleList } from "./lib/hub";
import { setPeopleProject } from "./lib/people";
import { InstanceRegisterBanner, InstanceRevoked } from "./components/InstanceGate";
import Chat from "./routes/Chat";
import Debug from "./routes/Debug";
import Docs from "./routes/Docs";
import Login from "./routes/Login";
import Onboarding from "./routes/Onboarding";
import Board from "./routes/Board";
import Panorama from "./routes/Panorama";
import Settings from "./routes/Settings";
import Study from "./routes/Study";
import Team from "./routes/Team";
import Work from "./routes/Work";

function Sidebar() {
  const { language, t } = useLanguage();
  // Refetch on navigation so the count is fresh after a sync in Settings.
  const chunkCount = useChunkCount(useLocation().pathname);
  const { mode, user, isAdmin, rolesIn, signOut } = useAuth();
  const { projectId } = useProject();
  const team = mode === "team";
  setPeopleProject(projectId, team); // before the children render, so their avatars can ask for GitHub logins
  const roles = Object.values(user?.roles ?? {}).flatMap(roleList);
  const managesSomething = isAdmin || roles.some((r) => r === "product_owner" || r === "scrum_master" || r === "security");
  const guidesSomething = managesSomething || roles.some((r) => r === "tech_lead");
  // Collaborators ask questions and read the documentation; the code tools are not part of their role.
  const codeTools = !isCollaborator(rolesIn(projectId));
  const navItems = team
    ? [
        { to: "/", label: t("nav_work"), icon: Briefcase, end: true },
        { to: "/board", label: t("nav_board"), icon: KanbanSquare, end: false },
        { to: "/chat", label: t("nav_chat"), icon: MessageSquare, end: false },
        { to: "/docs", label: t("nav_docs"), icon: FileText, end: false },
        ...(codeTools
          ? [
              { to: "/debug", label: t("nav_debug"), icon: Bug, end: false },
              { to: "/onboarding", label: t("nav_onboarding"), icon: Footprints, end: false },
            ]
          : []),
        ...(guidesSomething ? [{ to: "/panorama", label: t("nav_panorama"), icon: LayoutDashboard, end: false }] : []),
        ...(managesSomething ? [{ to: "/team", label: t("nav_team"), icon: Users, end: false }] : []),
        ...(isAdmin ? [{ to: "/settings", label: t("nav_settings"), icon: SettingsIcon, end: false }] : []),
      ]
    : [
        { to: "/", label: t("nav_chat"), icon: MessageSquare, end: true },
        { to: "/docs", label: t("nav_docs"), icon: FileText, end: false },
        { to: "/debug", label: t("nav_debug"), icon: Bug, end: false },
        { to: "/onboarding", label: t("nav_onboarding"), icon: Footprints, end: false },
        { to: "/settings", label: t("nav_settings"), icon: SettingsIcon, end: false },
      ];
  const myRoles = rolesIn(projectId);
  // Manual grouping: the "es" locale leaves four-digit numbers ungrouped.
  const formattedCount =
    chunkCount === null ? null : String(chunkCount).replace(/\B(?=(\d{3})+(?!\d))/g, language === "es" ? "." : ",");

  return (
    <aside className="flex w-[240px] shrink-0 flex-col gap-6 bg-gradient-to-b from-side-bg to-side-bg2 px-4 py-5 text-side-ink">
      <div className="flex items-center gap-2.5 px-2">
        <img src="/icon.svg" alt="" className="h-9 w-9 rounded-lg shadow-sm" />
        <span className="font-display text-xl font-bold tracking-wide">Beacon</span>
      </div>

      <div className="flex flex-col gap-1.5 rounded-xl border border-side-line bg-side-card p-3">
        <label htmlFor="project-select" className="text-xs font-semibold text-side-muted">
          {t("sidebar_project")}
        </label>
        <ProjectSelector id="project-select" />
        {formattedCount !== null && (
          <div className="flex items-center gap-1.5 text-xs text-side-muted">
            <span className="h-2 w-2 rounded-full bg-[#4ade80]" />
            <span>{t("sidebar_chunks", { n: formattedCount })}</span>
          </div>
        )}
      </div>

      <nav className="flex flex-col gap-0.5">
        {navItems.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex h-[38px] items-center gap-2.5 rounded-lg px-3 text-sm transition-colors ${
                isActive ? "bg-side-active font-semibold text-side-ink" : "text-side-muted hover:bg-side-hover hover:text-side-ink"
              }`
            }
          >
            <Icon size={17} strokeWidth={1.75} />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto flex flex-col gap-2.5">
        {team && user && (
          <div className="flex items-center gap-2.5 rounded-xl border border-side-line bg-side-card px-3 py-2.5">
            <Avatar name={user.name} size={30} />
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="truncate text-sm font-semibold">{user.name}</span>
              <span className="truncate text-xs text-side-muted">{myRoles.length ? myRoles.map((r) => t(`role_${r}` as "role_admin")).join(" · ") : t("role_none")}</span>
            </div>
            <button type="button" onClick={signOut} className="shrink-0 text-side-muted hover:text-side-ink" aria-label={t("logout")} title={t("logout")}>
              <LogOut size={16} />
            </button>
          </div>
        )}
        <ThemeToggle />
        <div className="flex items-center justify-between gap-2">
          <label htmlFor="language-select" className="text-xs text-side-muted">
            {t("sidebar_language")}
          </label>
          <LanguageSelector id="language-select" />
        </div>
      </div>
    </aside>
  );
}

function LicenseBanner() {
  const { t } = useLanguage();
  const { licenseExpired, isAdmin } = useAuth();
  if (!licenseExpired) return null;
  return (
    <div role="alert" className="border-b border-danger-line bg-danger-bg px-6 py-2.5 text-sm text-danger-ink">
      {t("license_expired")} {isAdmin && <NavLink to="/team" className="font-semibold underline">{t("license_renew")}</NavLink>}
    </div>
  );
}

function HubOfflineBanner() {
  const { t } = useLanguage();
  const { hubOffline } = useAuth();
  if (!hubOffline) return null;
  return (
    <div role="status" className="border-b border-graph-line bg-graph-bg px-6 py-2.5 text-sm text-graph-ink">
      {t("hub_offline")}
    </div>
  );
}

function Shell() {
  const { mode, user, isAdmin, instance } = useAuth();
  if (mode === "loading") return <div className="h-screen bg-ground" />;
  if (instance?.revoked) return <InstanceRevoked />;
  if (mode === "team" && !user) return <Login />;
  const team = mode === "team";
  return (
    <ProjectProvider key={user?.sub ?? "standalone"}>
      <div className="flex h-screen bg-ground text-ink">
        <Sidebar />
        <main className="min-w-0 flex-1 overflow-y-auto">
          <LicenseBanner />
          {team && <HubOfflineBanner />}
          {team && <InstanceRegisterBanner />}
          <Routes>
            <Route path="/" element={team ? <Work /> : <Chat />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/docs" element={<Docs />} />
            <Route path="/debug" element={<Debug />} />
            <Route path="/onboarding" element={<Onboarding />} />
            <Route path="/board" element={team ? <Board /> : <Navigate to="/" />} />
            <Route path="/panorama" element={team ? <Panorama /> : <Navigate to="/" />} />
            <Route path="/team" element={team ? <Team /> : <Navigate to="/" />} />
            <Route path="/settings" element={isAdmin ? <Settings /> : <Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </ProjectProvider>
  );
}

export default function App() {
  // Study mode (`beacon study`) is a standalone screen, without sidebar or projects.
  if (useLocation().pathname.startsWith("/study")) return <Study />;
  return (
    <LanguageProvider>
      <AuthProvider>
        <Shell />
      </AuthProvider>
    </LanguageProvider>
  );
}
