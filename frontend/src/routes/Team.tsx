import { ExternalLink, Users } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../components/AuthProvider";
import { useLanguage } from "../components/LanguageSelector";
import { ApiError } from "../lib/api";
import { hub, type AuditEvent, type HubProject, type Org, type TeamUser } from "../lib/hub";
import { LIMITS } from "../lib/limits";
import { cardClass, hintClass, inputClass, primaryButton, secondaryButton } from "../lib/ui";
import { Avatar, RoleBadge } from "../components/Colorful";
import PageHeader from "../components/PageHeader";
import Section from "../components/Section";

// The team as Beacon Local sees it. The account (people, role tags, projects, integrations, plan and registered
// computers) is managed in the Beacon Hub portal, where it is validated; here each person only sets their own accounts.
export default function Team() {
  const { t, language } = useLanguage();
  const { user, isAdmin, refresh } = useAuth();
  const [org, setOrg] = useState<Org | null>(null);
  const [me, setMe] = useState<TeamUser | null>(null);
  const [projects, setProjects] = useState<HubProject[]>([]);
  const [audit, setAudit] = useState<AuditEvent[] | null>(null);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [ids, setIds] = useState({ github_login: "", jira_user: "" });
  const [portalUrl, setPortalUrl] = useState<string | null>(null);

  useEffect(() => {
    hub.status().then((s) => setPortalUrl(s.portal_url ?? null)).catch(() => {});
  }, []);

  const load = useCallback(() => {
    hub.org().then(setOrg).catch(() => {});
    hub.projects().then((p) => setProjects(p.projects)).catch(() => {});
    hub.audit().then((a) => setAudit(a.events)).catch(() => setAudit(null));
    hub.users().then((u) => {
      const mine = u.users.find((x) => x.id === user?.sub) ?? null;
      setMe(mine);
      setIds({ github_login: mine?.github_login ?? "", jira_user: mine?.jira_user ?? "" });
    }).catch(() => {});
  }, [user?.sub]);

  useEffect(load, [load]);

  const saveIds = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setMessage(null);
    try {
      await hub.patchUser(user.sub, { github_login: ids.github_login.trim(), jira_user: ids.jira_user.trim() });
      setMessage({ ok: true, text: t("team_saved") });
      load();
      await refresh();
    } catch (err) {
      setMessage({ ok: false, text: err instanceof ApiError ? err.message : String(err) });
    }
  };

  const dateTime = (ts: number) => new Date(ts * 1000).toLocaleString(language, { dateStyle: "short", timeStyle: "short" });
  const roleLabel = (r: string) => t(`role_${r}` as "role_admin");
  const portal = portalUrl ? `${portalUrl.replace(/\/$/, "")}/portal.html` : null;

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-10 px-10 pb-12 pt-6">
      <PageHeader icon={Users} title={t("nav_team")} subtitle={org ? t("team_subtitle", { org: org.name }) : undefined}>
        {portal && (
          <a href={portal} target="_blank" rel="noreferrer" className={isAdmin ? primaryButton : secondaryButton}>
            <ExternalLink size={15} aria-hidden="true" />
            {isAdmin ? t("team_manage_portal") : t("team_portal")}
          </a>
        )}
      </PageHeader>

      {message && (
        <p
          role={message.ok ? "status" : "alert"}
          className={`rounded-xl border px-4 py-3 text-sm ${message.ok ? "border-line bg-surface" : "border-danger-line bg-danger-bg text-danger-ink"}`}
        >
          {message.text}
        </p>
      )}

      {org && (
        <Section title={t("team_plan")} description={t("team_readonly_hint")}>
          <div className="flex flex-wrap items-center gap-x-8 gap-y-2 rounded-2xl bg-gradient-to-r from-[var(--hero-from)] to-[var(--hero-to)] px-5 py-4 text-sm text-white [&_.text-muted]:text-white/75">
            <div>
              <div className="text-xs text-muted">{t("team_current_plan")}</div>
              <div className="font-semibold">{org.plan_label}</div>
            </div>
            <div>
              <div className="text-xs text-muted">{org.expired ? t("team_expired_on") : t("team_valid_until")}</div>
              <div className={`font-semibold ${org.expired ? "text-danger-ink" : ""}`}>
                {new Date(org.period_end * 1000).toLocaleDateString(language)}
                {!org.expired && <span className="ml-1 font-normal text-white/80">({t("team_days_left", { n: org.days_left })})</span>}
              </div>
            </div>
            <div>
              <div className="text-xs text-muted">{t("team_seats")}</div>
              <div className="font-semibold">
                {org.seats_used} / {org.seats}
              </div>
            </div>
            <div>
              <div className="text-xs text-muted">{t("team_free_users")}</div>
              <div className="font-semibold">{org.free_users}</div>
            </div>
          </div>
        </Section>
      )}

      {me && (
        <Section title={t("team_my_ids")} description={t("team_my_ids_hint")}>
          <form className={`${cardClass} flex flex-wrap items-end gap-3`} onSubmit={saveIds}>
            <label className="flex flex-col gap-1 text-xs font-semibold text-muted">
              GitHub
              <input className={`${inputClass} h-9 w-48 font-mono text-[13px]`} placeholder="Ej.: diego-munoz" maxLength={LIMITS.githubLogin} pattern="[A-Za-z0-9][A-Za-z0-9\-]*" title={t("hint_github_login")} value={ids.github_login} onChange={(e) => setIds({ ...ids, github_login: e.target.value })} />
              <span className={`${hintClass} w-48 font-normal`}>{t("hint_github_login")}</span>
            </label>
            {org?.jira_connected && (
              <label className="flex flex-col gap-1 text-xs font-semibold text-muted">
                Jira
                <input className={`${inputClass} h-9 w-56 font-mono text-[13px]`} placeholder={t("team_jira_user")} maxLength={LIMITS.jiraUser} value={ids.jira_user} onChange={(e) => setIds({ ...ids, jira_user: e.target.value })} />
              </label>
            )}
            <button type="submit" className={secondaryButton}>
              {t("settings_save")}
            </button>
          </form>
        </Section>
      )}

      <Section title={t("team_projects")} description={t("team_projects_hint")}>
        {projects.length === 0 && <p className="text-sm text-muted">{t("team_no_projects")}</p>}
        {projects.map((p) => (
          <div key={p.id} className={`${cardClass} flex flex-col gap-3`}>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <span className="font-semibold">{p.name}</span>
              <span className="font-mono text-xs text-muted">{p.id}</span>
              {p.github_repo && <span className="font-mono text-xs text-ink-2">GitHub · {p.github_repo}</span>}
              {p.jira_project && <span className="font-mono text-xs text-ink-2">Jira · {p.jira_project}</span>}
            </div>
            <ul className="flex flex-col divide-y divide-line text-sm">
              {p.members.map((m) => (
                <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
                  <span className="flex items-center gap-2">
                    <Avatar name={m.name} size={24} login={m.github_login} />
                    {m.name}
                  </span>
                  <span className="flex flex-wrap gap-1">
                    {m.roles.map((r) => (
                      <RoleBadge key={r} role={r} label={roleLabel(r)} />
                    ))}
                  </span>
                </li>
              ))}
              {p.members.length === 0 && <li className="py-1.5 text-muted">{t("team_no_members")}</li>}
            </ul>
          </div>
        ))}
      </Section>

      {audit && (
        <Section title={t("team_audit")} description={t("team_audit_hint")}>
          <div className={`${cardClass} max-h-[420px] overflow-auto p-0`}>
            <table className="w-full text-[13px]">
              <thead className="sticky top-0 bg-surface text-left text-xs text-muted">
                <tr className="border-b border-line">
                  <th className="px-3 py-2 font-semibold">{t("team_when")}</th>
                  <th className="px-3 py-2 font-semibold">{t("team_who")}</th>
                  <th className="px-3 py-2 font-semibold">{t("sidebar_project")}</th>
                  <th className="px-3 py-2 font-semibold">{t("team_what")}</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((ev) => (
                  <tr key={ev.id} className="border-b border-line last:border-0">
                    <td className="whitespace-nowrap px-3 py-1.5 text-ink-2">{dateTime(ev.ts)}</td>
                    <td className="px-3 py-1.5">{ev.user_name ?? "—"}</td>
                    <td className="px-3 py-1.5 font-mono text-xs">{ev.project_id ?? ""}</td>
                    <td className="px-3 py-1.5">
                      {ev.action}
                      {ev.detail && <span className="text-ink-2"> · {ev.detail}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}
    </div>
  );
}
