import { CalendarRange, ExternalLink, KanbanSquare, ListTodo, Send, Target } from "lucide-react";
import { useEffect, useState } from "react";
import { canSync, useAuth } from "../components/AuthProvider";
import { useLanguage } from "../components/LanguageSelector";
import { useProject } from "../components/ProjectSelector";
import { ApiError } from "../lib/api";
import { hub, type Board as BoardData, type BoardCard, type BoardColumn, type Org } from "../lib/hub";
import { cardClass, secondaryButton, tabClass, tabListClass } from "../lib/ui";
import PageHeader from "../components/PageHeader";

type Tab = "kanban" | "sprint" | "product";
type Load = { status: "loading" } | { status: "ok"; data: BoardData } | { status: "error"; message: string };

const COLUMNS: BoardColumn[] = ["todo", "doing", "done"];
const COLUMN_TONE: Record<BoardColumn, string> = { todo: "var(--c6)", doing: "var(--c1)", done: "var(--c4)" };
const errorText = (e: unknown) => (e instanceof ApiError ? e.message : String(e));

// The team's board read from Jira or GitHub: Kanban columns, sprint backlog and product backlog. Read only.
export default function Board() {
  const { t } = useLanguage();
  const { projectId, projects } = useProject();
  const { rolesIn } = useAuth();
  const [tab, setTab] = useState<Tab>("kanban");
  const [state, setState] = useState<Load>({ status: "loading" });
  const [org, setOrg] = useState<Org | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const project = projects.find((p) => p.id === projectId);
  // Product Owner, Scrum Master and tech lead may post the sprint's progress, the same roles that sync.
  const roles = rolesIn(projectId);
  const canShare = canSync(roles) || roles.includes("tech_lead");

  useEffect(() => {
    hub.org().then(setOrg, () => setOrg(null));
  }, []);

  useEffect(() => {
    if (!projectId) return;
    let alive = true;
    setState({ status: "loading" });
    hub.board(projectId).then(
      (data) => alive && setState({ status: "ok", data }),
      (e) => alive && setState({ status: "error", message: errorText(e) }),
    );
    return () => {
      alive = false;
    };
  }, [projectId]);

  const share = async () => {
    if (!projectId) return;
    try {
      await hub.boardToSlack(projectId);
      setNotice({ ok: true, text: t("board_slack_done") });
    } catch (e) {
      setNotice({ ok: false, text: errorText(e) });
    }
  };

  const data = state.status === "ok" ? state.data : null;
  const source = data ? (data.source === "jira" ? "Jira" : "GitHub") : "Jira / GitHub";
  const tabs: { id: Tab; label: string; icon: typeof KanbanSquare }[] = [
    { id: "kanban", label: t("board_tab_kanban"), icon: KanbanSquare },
    ...(data?.type === "scrum" ? [{ id: "sprint" as const, label: t("board_tab_sprint"), icon: CalendarRange }] : []),
    ...(data?.type === "scrum" ? [{ id: "product" as const, label: t("board_tab_product"), icon: ListTodo }] : []),
  ];

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-6">
      <PageHeader icon={KanbanSquare} title={t("board_title")} subtitle={t("board_subtitle", { project: project?.name ?? projectId ?? "", source })}>
        {canShare && org?.slack_connected && data && (
          <button type="button" className={secondaryButton} onClick={share}>
            <Send size={14} /> {t("board_slack")}
          </button>
        )}
      </PageHeader>

      {notice && (
        <p role={notice.ok ? "status" : "alert"} className={`text-sm ${notice.ok ? "text-ok" : "text-danger-ink"}`}>
          {notice.text}
        </p>
      )}
      {state.status === "loading" && <p className="text-sm text-muted">{t("board_loading")}</p>}
      {state.status === "error" && (
        <p role="alert" className="text-sm text-danger-ink">
          {state.message}
        </p>
      )}

      {data && (
        <>
          <SprintHeader data={data} />
          <div role="tablist" className={tabListClass}>
            {tabs.map(({ id, label, icon: Icon }) => (
              <button key={id} type="button" role="tab" aria-selected={tab === id} className={tabClass(tab === id)} onClick={() => setTab(id)}>
                <Icon size={15} /> {label}
              </button>
            ))}
          </div>
          {tab === "kanban" && (
            <div className="grid gap-4 md:grid-cols-3">
              {COLUMNS.map((c) => (
                <section key={c} className="flex min-w-0 flex-col gap-2 rounded-2xl border border-line bg-surface-2 p-3">
                  <h2 className="flex items-center gap-2 px-1 text-sm font-semibold text-ink">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: COLUMN_TONE[c] }} aria-hidden="true" />
                    {t(`board_col_${c}`)}
                    <span className="ml-auto text-xs font-medium text-muted">{data.columns[c].length}</span>
                  </h2>
                  {data.columns[c].length === 0 && <p className="px-1 text-xs text-muted">{t("board_empty")}</p>}
                  {data.columns[c].map((card) => (
                    <Card key={card.id} card={card} source={source} />
                  ))}
                </section>
              ))}
            </div>
          )}
          {tab === "sprint" && <CardList hint={t("board_sprint_hint")} cards={data.issues} source={source} showColumn />}
          {tab === "product" && <CardList hint={t("board_product_hint")} cards={data.backlog} source={source} />}
          {data.source === "github" && <p className="text-xs text-muted">{t("board_github_hint")}</p>}
        </>
      )}
    </div>
  );
}

function SprintHeader({ data }: { data: BoardData }) {
  const { t } = useLanguage();
  const s = data.summary;
  if (!data.sprint) return <p className="text-sm text-ink-2">{t("board_no_sprint")}</p>;
  return (
    <div className={`${cardClass} flex flex-col gap-3`}>
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-display text-lg font-semibold text-ink">{data.sprint.name}</span>
        {s.days_left !== null && <span className="rounded-full bg-surface-2 px-2.5 py-0.5 text-xs font-semibold text-ink-2">{t("board_days_left", { n: s.days_left })}</span>}
        <span className="ml-auto text-sm text-ink-2">{t("board_progress", { done: s.done, total: s.total, p: s.progress })}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-surface-2" role="progressbar" aria-valuenow={s.progress} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full rounded-full bg-accent" style={{ width: `${s.progress}%` }} />
      </div>
      {data.sprint.goal && (
        <p className="flex items-start gap-2 text-sm text-ink-2">
          <Target size={15} className="mt-0.5 shrink-0" /> {t("board_goal", { goal: data.sprint.goal })}
        </p>
      )}
    </div>
  );
}

function Card({ card, source, showColumn }: { card: BoardCard; source: string; showColumn?: boolean }) {
  const { t } = useLanguage();
  return (
    <article className="flex flex-col gap-1.5 rounded-xl border border-line bg-surface p-3 shadow-card">
      <div className="flex items-start gap-2">
        <span className="shrink-0 font-mono text-xs text-muted">{card.ref}</span>
        <span className="min-w-0 flex-1 text-sm font-medium text-ink">{card.title}</span>
        <a href={card.url} target="_blank" rel="noreferrer" className="shrink-0 text-muted hover:text-accent-ink" aria-label={t("board_open", { source })} title={t("board_open", { source })}>
          <ExternalLink size={14} />
        </a>
      </div>
      <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-2">
        {showColumn && (
          <span className="rounded-full px-2 py-px font-semibold" style={{ background: "var(--surface-2)", color: COLUMN_TONE[card.column] }}>
            {t(`board_col_${card.column}`)}
          </span>
        )}
        {card.assignees.map((a) => (
          <span key={a} className="rounded-full bg-surface-2 px-2 py-px">
            {a}
          </span>
        ))}
        {card.labels.slice(0, 4).map((l) => (
          <span key={l} className="rounded-full border border-line px-2 py-px">
            {l}
          </span>
        ))}
      </div>
    </article>
  );
}

function CardList({ hint, cards, source, showColumn }: { hint: string; cards: BoardCard[]; source: string; showColumn?: boolean }) {
  const { t } = useLanguage();
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm text-ink-2">{hint}</p>
      {cards.length === 0 && <p className="text-sm text-muted">{t("board_empty")}</p>}
      {cards.map((card) => (
        <Card key={card.id} card={card} source={source} showColumn={showColumn} />
      ))}
    </div>
  );
}
