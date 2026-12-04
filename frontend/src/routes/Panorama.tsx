import { BookCheck, LayoutDashboard, CalendarRange, Gauge, Network, Radar, Scale, Send, ThumbsDown, ThumbsUp, Trash2, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { useAuth } from "../components/AuthProvider";
import { PersonAvatar } from "../components/PersonAvatar";
import { ImpactView } from "../components/IssueTools";
import { useLanguage } from "../components/LanguageSelector";
import { useProject } from "../components/ProjectSelector";
import { ApiError } from "../lib/api";
import { hub, type Decision, type FeedbackItem, type FeedbackQueue, type Impact, type Insights, type KnowledgeMap, type KnowledgeStats, type SprintSummary, type VerifiedAnswerItem } from "../lib/hub";
import { LIMITS } from "../lib/limits";
import { cardClass, hintClass, inputClass, primaryButton, secondaryButton, subheadClass, tabClass, tabListClass } from "../lib/ui";
import PageHeader from "../components/PageHeader";

type Tab = "knowledge" | "sprint" | "gaps" | "impact" | "verified" | "decisions" | "feedback";
type Load<T> = { status: "loading" } | { status: "ok"; data: T } | { status: "error"; message: string };

const errorText = (e: unknown) => (e instanceof ApiError ? e.message : String(e));

function useLoad<T>(fn: (() => Promise<T>) | null, deps: unknown[]): [Load<T>, () => void] {
  const [state, setState] = useState<Load<T>>({ status: "loading" });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!fn) return;
    let alive = true;
    setState({ status: "loading" });
    fn().then(
      (data) => alive && setState({ status: "ok", data }),
      (e) => alive && setState({ status: "error", message: errorText(e) }),
    );
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return [state, () => setTick((n) => n + 1)];
}

function Status<T>({ load, children }: { load: Load<T>; children: (data: T) => React.ReactNode }) {
  const { t } = useLanguage();
  if (load.status === "loading") return <p className="text-sm text-ink-2">{t("work_loading")}</p>;
  if (load.status === "error") return <p className="rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-ink">{load.message}</p>;
  return <>{children(load.data)}</>;
}

const riskClass: Record<string, string> = {
  alto: "bg-danger-bg text-danger-ink",
  medio: "bg-accent-tint text-accent-ink",
  bajo: "bg-surface-2 text-ok",
};

function KnowledgeTab({ projectId }: { projectId: string }) {
  const { t } = useLanguage();
  const [load] = useLoad<KnowledgeMap>(() => hub.knowledge(projectId), [projectId]);
  return (
    <Status load={load}>
      {(km) => (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-ink-2">{t("pano_knowledge_intro", { bus: km.project_bus_factor, people: km.people })}</p>
          {!!km.unprotected && (
            <p className="flex items-start gap-2 rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-ink">
              <TriangleAlert size={16} className="mt-0.5 shrink-0" aria-hidden="true" /> {t("pano_unprotected_intro", { n: km.unprotected })}
            </p>
          )}
          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full text-left text-[13px]">
              <thead className="bg-surface-2 text-xs text-muted">
                <tr>
                  <th className="px-3 py-2">{t("pano_module")}</th>
                  <th className="px-3 py-2">{t("pano_bus_factor")}</th>
                  <th className="px-3 py-2">{t("pano_experts")}</th>
                  <th className="px-3 py-2">{t("pano_files")}</th>
                  <th className="px-3 py-2">{t("pano_verified_col")}</th>
                  <th className="px-3 py-2">{t("pano_tests")}</th>
                </tr>
              </thead>
              <tbody>
                {km.modules.map((m) => (
                  <tr key={m.module} className="border-t border-line">
                    <td className="px-3 py-2 font-mono">{m.module}</td>
                    <td className="px-3 py-2">
                      <span className={`whitespace-nowrap rounded-full px-2 py-px text-[11px] font-semibold ${riskClass[m.risk] ?? ""}`}>
                        {m.bus_factor} · {t(`pano_risk_${m.risk}` as "pano_risk_alto")}
                      </span>
                      {m.unprotected && (
                        <span className="ml-1 whitespace-nowrap rounded-full bg-danger-bg px-2 py-px text-[11px] text-danger-ink">{t("pano_unprotected")}</span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <span className="flex flex-wrap gap-2">
                        {m.experts.slice(0, 3).map((e) => (
                          <span key={e.name} className="inline-flex items-center gap-1">
                            <PersonAvatar name={e.name} size={18} /> {e.name} <span className="text-muted">({e.commits})</span>
                          </span>
                        ))}
                      </span>
                    </td>
                    <td className="px-3 py-2">{m.files}</td>
                    <td className="px-3 py-2">{m.verified ?? 0}</td>
                    <td className="px-3 py-2">{m.tests}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-muted">{t("pano_knowledge_hint")}</p>
        </div>
      )}
    </Status>
  );
}

function summaryText(s: SprintSummary, t: ReturnType<typeof useLanguage>["t"]) {
  const lines = [t("pano_sprint_slack_head", { days: s.days, commits: s.commits })];
  for (const g of s.issues.slice(0, 12)) lines.push(`• ${g.issue}: ${g.commits.length} — ${g.commits[0]?.message ?? ""}`);
  return lines.join("\n");
}

function SprintTab({ projectId }: { projectId: string }) {
  const { t } = useLanguage();
  const [days, setDays] = useState(14);
  const [load] = useLoad<SprintSummary>(() => hub.summary(projectId, days), [projectId, days]);
  const [shared, setShared] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-3">
      <label className="flex items-center gap-2 text-sm">
        {t("pano_sprint_days")}
        <select className="h-[30px] rounded-lg border border-line-strong bg-surface px-2 text-[13px]" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          {[7, 14, 30, 60, 90].map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      </label>
      <Status load={load}>
        {(s) => (
          <div className="flex flex-col gap-3">
            <p className="text-sm text-ink-2">{t("pano_sprint_intro", { commits: s.commits, people: s.authors.length, days: s.days })}</p>
            <div className="flex flex-wrap gap-2 text-xs">
              {s.modules.slice(0, 8).map((m) => (
                <span key={m.module} className="rounded-full bg-surface-2 px-2 py-1 font-mono">
                  {m.module} · {m.changes}
                </span>
              ))}
            </div>
            <ul className="flex flex-col gap-2">
              {s.issues.map((g) => (
                <li key={g.issue} className="rounded-lg border border-line px-3 py-2 text-[13px]">
                  <span className="font-semibold">{g.issue}</span>
                  <ul className="mt-1 flex flex-col gap-0.5 text-xs text-ink-2">
                    {g.commits.slice(0, 4).map((c) => (
                      <li key={c.sha}>
                        <span className="font-mono text-muted">{c.sha}</span> {c.message} · {c.author}
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
            <div className="flex items-center gap-2">
              <button
                type="button"
                className={`${secondaryButton} flex w-fit items-center gap-1.5`}
                onClick={() =>
                  hub.shareSlack(projectId, summaryText(s, t)).then(
                    () => setShared(t("work_slack_done")),
                    (e) => setShared(errorText(e)),
                  )
                }
              >
                <Send size={14} /> {t("pano_sprint_share")}
              </button>
              {shared && <span className="text-xs text-ink-2">{shared}</span>}
            </div>
          </div>
        )}
      </Status>
    </div>
  );
}

function Rate({ value }: { value: number }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-1.5 w-20 overflow-hidden rounded-full bg-surface-2">
        <span className="block h-full bg-accent" style={{ width: `${Math.round(value * 100)}%` }} />
      </span>
      {Math.round(value * 100)}%
    </span>
  );
}

function GapsTab({ projectId }: { projectId: string }) {
  const { t } = useLanguage();
  const [load] = useLoad<Insights>(() => hub.insights(projectId), [projectId]);
  return (
    <Status load={load}>
      {(d) => (
        <div className="flex flex-col gap-5">
          <p className="text-sm text-ink-2">{t("pano_gaps_intro", { questions: d.questions, no_info: d.no_info })}</p>
          {d.questions === 0 ? (
            <p className="text-sm text-muted">{t("pano_gaps_empty")}</p>
          ) : (
            <>
              <div className="flex flex-col gap-2">
                <h3 className="text-sm font-semibold">{t("pano_radar_title")}</h3>
                <p className="text-xs text-muted">{t("pano_radar_hint")}</p>
                {d.radar.map((r) => (
                  <div key={r.module} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line px-3 py-2 text-[13px]">
                    <span className="font-mono">{r.module}</span>
                    <span className="flex items-center gap-3 text-xs text-ink-2">
                      {t("pano_questions", { n: r.questions })} <Rate value={r.no_info_rate} />
                    </span>
                  </div>
                ))}
              </div>
              <div className="flex flex-col gap-2">
                <h3 className="text-sm font-semibold">{t("pano_gaps_title")}</h3>
                <p className="text-xs text-muted">{t("pano_gaps_hint")}</p>
                {d.gaps.map((r) => (
                  <div key={r.module} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line px-3 py-2 text-[13px]">
                    <span className="font-mono">{r.module}</span>
                    <span className="flex items-center gap-3 text-xs text-ink-2">
                      {t("pano_questions", { n: r.questions })} · {t("pano_verified_docs", { v: r.verified, n: r.docs })} <Rate value={r.verified_rate} />
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}
    </Status>
  );
}

function ImpactTab({ projectId }: { projectId: string }) {
  const { t } = useLanguage();
  const [names, setNames] = useState("");
  const [state, setState] = useState<Load<Impact> | null>(null);
  const run = async () => {
    const targets = names.split(/[\s,]+/).filter(Boolean).slice(0, 10);
    if (targets.length === 0) return;
    setState({ status: "loading" });
    try {
      setState({ status: "ok", data: await hub.impact(projectId, targets) });
    } catch (e) {
      setState({ status: "error", message: errorText(e) });
    }
  };
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-ink-2">{t("pano_impact_intro")}</p>
      <form
        className="flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <input className={`${inputClass} min-w-[260px] flex-1 font-mono`} value={names} onChange={(e) => setNames(e.target.value)} placeholder="parse_dict_header, _encode_files" aria-label={t("pano_impact_label")} maxLength={2000} />
        <button type="submit" className={primaryButton} disabled={!names.trim() || state?.status === "loading"}>
          {t("pano_impact_run")}
        </button>
        <span className={`${hintClass} w-full`}>{t("hint_impact_names")}</span>
      </form>
      {state && <Status load={state}>{(impact) => <ImpactView impact={impact} />}</Status>}
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="flex flex-col gap-0.5 rounded-lg border border-line px-3 py-2">
      <span className="text-xs text-muted">{label}</span>
      <span className="text-lg font-semibold">{value}</span>
      {hint && <span className="text-[11px] text-muted">{hint}</span>}
    </div>
  );
}

function KnowledgeStatsView({ projectId }: { projectId: string }) {
  const { t } = useLanguage();
  const [load] = useLoad<KnowledgeStats>(() => hub.knowledgeStats(projectId), [projectId]);
  if (load.status !== "ok") return null;
  const s = load.data;
  return (
    <section className="flex flex-col gap-2">
      <h3 className={subheadClass}>{t("kstats_title")}</h3>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <Stat label={t("kstats_answers")} value={s.answers} />
        <Stat label={t("kstats_reuses")} value={s.reuses} hint={t("kstats_reused", { n: s.answers_reused })} />
        <Stat label={t("kstats_docs")} value={t("kstats_docs_value", { v: s.docs_verified, n: s.docs })} />
        <Stat label={t("kstats_decisions")} value={s.decisions} />
        <Stat label={t("kstats_pending")} value={s.answers_pending + s.docs_pending} />
        <Stat label={t("kstats_queue")} value={s.queue} />
        <Stat label={t("kstats_review")} value={s.median_review_hours === null ? "—" : t("kstats_hours", { h: s.median_review_hours })} />
      </div>
    </section>
  );
}

function DecisionsTab({ projectId, canDelete }: { projectId: string; canDelete: boolean }) {
  const { t, language } = useLanguage();
  const [load, reload] = useLoad<{ decisions: Decision[] }>(() => hub.decisions(projectId), [projectId]);
  const empty = { title: "", why: "", link: "", files: "" };
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await hub.addDecision(projectId, { title: form.title, why: form.why, link: form.link, files: form.files.split(",").map((f) => f.trim()).filter(Boolean) });
      setForm(empty);
      reload();
    } catch (err) {
      setError(errorText(err));
    }
  };
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-ink-2">{t("dec_intro")}</p>
      <form className="flex flex-col gap-2" onSubmit={submit}>
        <input className={inputClass} placeholder={t("dec_title")} aria-label={t("dec_title")} maxLength={LIMITS.decisionTitle.max} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        <span className={hintClass}>{t("hint_dec_title")}</span>
        <textarea className={`${inputClass} min-h-[80px] py-2`} placeholder={t("dec_why")} aria-label={t("dec_why")} maxLength={LIMITS.decisionWhy.max} value={form.why} onChange={(e) => setForm({ ...form, why: e.target.value })} />
        <span className={hintClass}>{t("hint_dec_why")}{form.why.length >= LIMITS.decisionWhy.max * 0.8 && ` · ${t("char_count", { n: form.why.length, max: LIMITS.decisionWhy.max })}`}</span>
        <div className="flex flex-wrap gap-2">
          <label className="flex min-w-[240px] flex-1 flex-col gap-1">
            <input className={`${inputClass} font-mono`} placeholder={t("dec_files")} aria-label={t("dec_files")} value={form.files} onChange={(e) => setForm({ ...form, files: e.target.value })} />
            <span className={hintClass}>{t("hint_dec_files")}</span>
          </label>
          <label className="flex min-w-[240px] flex-1 flex-col gap-1">
            <input className={inputClass} type="url" placeholder={t("dec_link")} aria-label={t("dec_link")} maxLength={LIMITS.link} value={form.link} onChange={(e) => setForm({ ...form, link: e.target.value })} />
            <span className={hintClass}>{t("hint_dec_link")}</span>
          </label>
          <button type="submit" className={`${primaryButton} self-start`} disabled={form.title.trim().length < LIMITS.decisionTitle.min || form.why.trim().length < LIMITS.decisionWhy.min}>
            {t("dec_add")}
          </button>
        </div>
        {error && <p className="text-xs text-danger-ink">{error}</p>}
      </form>
      <Status load={load}>
        {({ decisions }) =>
          decisions.length === 0 ? (
            <p className="text-sm text-muted">{t("dec_empty")}</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {decisions.map((d) => (
                <li key={d.id} className="flex flex-col gap-1 rounded-lg border border-line px-3 py-2 text-[13px]">
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-semibold">{d.title}</span>
                    {canDelete && (
                      <button type="button" className="shrink-0 text-muted hover:text-danger-ink" aria-label={t("dec_delete")} title={t("dec_delete")}
                        onClick={() => hub.deleteDecision(projectId, d.id).then(reload, () => {})}>
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                  <p className="whitespace-pre-wrap text-xs text-ink-2">{d.why}</p>
                  {d.files.length > 0 && <p className="font-mono text-[11px] text-muted">{d.files.join("  ")}</p>}
                  <p className="text-xs text-muted">
                    {[d.author, new Date(d.ts * 1000).toLocaleDateString(language)].filter(Boolean).join(" · ")}
                    {d.link && (
                      <>
                        {" · "}
                        <a href={d.link} target="_blank" rel="noreferrer" className="text-accent-ink underline">{d.link}</a>
                      </>
                    )}
                  </p>
                </li>
              ))}
            </ul>
          )
        }
      </Status>
    </div>
  );
}

function VerifiedTab({ projectId, canVerify }: { projectId: string; canVerify: boolean }) {
  const { t, language } = useLanguage();
  const [load, reload] = useLoad<{ answers: VerifiedAnswerItem[] }>(() => hub.verifiedAnswers(projectId), [projectId]);
  return (
    <div className="flex flex-col gap-4">
    <KnowledgeStatsView projectId={projectId} />
    <Status load={load}>
      {({ answers }) =>
        answers.length === 0 ? (
          <p className="text-sm text-muted">{t("pano_verified_empty")}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {answers.map((a) => (
              <li key={a.id} className="flex flex-col gap-1 rounded-lg border border-line px-3 py-2 text-[13px]">
                <div className="flex items-start justify-between gap-2">
                  <span className="font-semibold">{a.question}</span>
                  {canVerify && (
                    <button
                      type="button"
                      className="shrink-0 text-muted hover:text-danger-ink"
                      aria-label={t("pano_verified_delete")}
                      title={t("pano_verified_delete")}
                      onClick={() => hub.deleteVerifiedAnswer(projectId, a.id).then(reload, () => {})}
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
                <p className="line-clamp-3 text-xs text-ink-2">{a.answer}</p>
                <p className="text-xs text-muted">
                  {t("pano_verified_by", { name: a.reviewer, date: new Date(a.ts * 1000).toLocaleDateString(language) })}
                  {a.corrected && ` · ${t("pano_verified_corrected")}`}
                  {!a.valid && ` · ${t("pano_verified_invalid")}`}
                  {a.stale_files.length > 0 && ` · ${t("pano_verified_stale", { files: a.stale_files.join(", ") })}`}
                </p>
              </li>
            ))}
          </ul>
        )
      }
    </Status>
    </div>
  );
}

function FeedbackEntry({ projectId, item, onDone }: { projectId: string; item: FeedbackItem; onDone: () => void }) {
  const { t, language } = useLanguage();
  const [editing, setEditing] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
      onDone();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };
  // Verifying stores the (corrected) answer for similar questions and closes every open vote on this question.
  const verify = (answer: string) =>
    act(() => hub.verifyAnswer(projectId, { question: item.question, answer, sources: item.sources, corrected: answer !== item.answer }));
  return (
    <li className="flex flex-col gap-1.5 rounded-lg border border-line px-3 py-2 text-[13px]">
      <div className="flex items-start justify-between gap-2">
        <span className="font-semibold">{item.question}</span>
        <span className="shrink-0 text-xs text-muted">
          {item.count > 0 && `${t("feedback_votes", { n: item.count })} · `}
          {new Date(item.ts * 1000).toLocaleDateString(language)}
        </span>
      </div>
      {item.recheck && item.recheck.length > 0 && (
        <p className="text-xs text-danger-ink">{t("feedback_recheck", { files: item.recheck.join(", ") })}</p>
      )}
      {item.comments.map((c, i) => (
        <p key={i} className="rounded bg-surface-2 px-2 py-1 text-xs italic text-ink-2">«{c}»</p>
      ))}
      {editing === null ? (
        <p className="line-clamp-4 whitespace-pre-wrap text-xs text-ink-2">{item.answer}</p>
      ) : (
        <textarea
          aria-label={t("verify_answer_edit")}
          className="min-h-[160px] w-full rounded-lg border border-line-strong bg-surface p-3 text-sm outline-none focus:border-accent"
          maxLength={LIMITS.answer}
          value={editing}
          onChange={(e) => setEditing(e.target.value)}
        />
      )}
      {item.sources.length > 0 && (
        <p className="font-mono text-[11px] text-muted">{item.sources.map((s) => `${s.file_path}:${s.start_line}`).join("  ")}</p>
      )}
      <div className="flex flex-wrap gap-2">
        {editing === null ? (
          <>
            <button type="button" className={item.vote === "down" ? primaryButton : secondaryButton} disabled={busy} onClick={() => setEditing(item.answer)}>
              {t("feedback_correct")}
            </button>
            {item.vote === "up" && (
              <button type="button" className={primaryButton} disabled={busy} onClick={() => verify(item.answer)}>
                {t("verify_answer")}
              </button>
            )}
            <button type="button" className={secondaryButton} disabled={busy}
              onClick={() => act(() => hub.resolveFeedback(projectId, item.id, "dismissed"))}>
              {t("feedback_dismiss")}
            </button>
          </>
        ) : (
          <>
            <button type="button" className={primaryButton} disabled={busy || !editing.trim()} onClick={() => verify(editing)}>
              {t("review_save_verify")}
            </button>
            <button type="button" className={secondaryButton} onClick={() => setEditing(null)}>
              {t("review_cancel")}
            </button>
          </>
        )}
      </div>
      {error && <p className="text-xs text-danger-ink">{error}</p>}
    </li>
  );
}

function FeedbackTab({ projectId }: { projectId: string }) {
  const { t } = useLanguage();
  const [load, reload] = useLoad<FeedbackQueue>(() => hub.feedbackQueue(projectId), [projectId]);
  return (
    <Status load={load}>
      {(q) => (
        <div className="flex flex-col gap-5">
          <p className="text-sm text-ink-2">{t("feedback_intro", { up: q.totals.up, down: q.totals.down, resolved: q.totals.resolved })}</p>
          {q.to_fix.length === 0 && q.to_verify.length === 0 && <p className="text-sm text-muted">{t("feedback_empty")}</p>}
          {q.to_fix.length > 0 && (
            <section className="flex flex-col gap-2">
              <h3 className={subheadClass}>
                <ThumbsDown size={14} /> {t("feedback_to_fix")}
              </h3>
              <ul className="flex flex-col gap-2">
                {q.to_fix.map((i) => <FeedbackEntry key={i.id} projectId={projectId} item={i} onDone={reload} />)}
              </ul>
            </section>
          )}
          {q.to_verify.length > 0 && (
            <section className="flex flex-col gap-2">
              <h3 className={subheadClass}>
                <ThumbsUp size={14} /> {t("feedback_to_verify")}
              </h3>
              <ul className="flex flex-col gap-2">
                {q.to_verify.map((i) => <FeedbackEntry key={i.id} projectId={projectId} item={i} onDone={reload} />)}
              </ul>
            </section>
          )}
        </div>
      )}
    </Status>
  );
}

// Team view for the people who guide the project: who knows what, what changed, where the code is hard and what is verified.
export default function Panorama() {
  const { t } = useLanguage();
  const { projectId, projects } = useProject();
  const { isAdmin, rolesIn } = useAuth();
  const [tab, setTab] = useState<Tab>("knowledge");
  const project = projects.find((p) => p.id === projectId);
  const canVerify = isAdmin || rolesIn(projectId).includes("tech_lead");
  const tabs: { id: Tab; label: string; icon: typeof Gauge }[] = [
    { id: "knowledge", label: t("pano_tab_knowledge"), icon: Network },
    { id: "sprint", label: t("pano_tab_sprint"), icon: CalendarRange },
    { id: "gaps", label: t("pano_tab_gaps"), icon: Radar },
    { id: "impact", label: t("pano_tab_impact"), icon: Gauge },
    { id: "verified", label: t("pano_tab_verified"), icon: BookCheck },
    { id: "decisions", label: t("pano_tab_decisions"), icon: Scale },
    ...(canVerify ? [{ id: "feedback" as const, label: t("pano_tab_feedback"), icon: ThumbsUp }] : []),
  ];

  return (
    <div className="flex flex-col gap-6 px-10 pb-10 pt-6">
      <PageHeader icon={LayoutDashboard} title={t("pano_title")} subtitle={project ? t("pano_subtitle", { project: project.name }) : t("no_projects")} />
      {projectId && (
        <>
          <div role="tablist" className={tabListClass}>
            {tabs.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={tab === id}
                onClick={() => setTab(id)}
                className={tabClass(tab === id)}
              >
                <Icon size={15} /> {label}
              </button>
            ))}
          </div>
          <section className={cardClass}>
            {tab === "knowledge" && <KnowledgeTab projectId={projectId} />}
            {tab === "sprint" && <SprintTab projectId={projectId} />}
            {tab === "gaps" && <GapsTab projectId={projectId} />}
            {tab === "impact" && <ImpactTab projectId={projectId} />}
            {tab === "verified" && <VerifiedTab projectId={projectId} canVerify={canVerify} />}
            {tab === "decisions" && <DecisionsTab projectId={projectId} canDelete={canVerify} />}
            {tab === "feedback" && canVerify && <FeedbackTab projectId={projectId} />}
          </section>
        </>
      )}
    </div>
  );
}
