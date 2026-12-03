// Calls to Beacon Hub, through Beacon Local's /hub proxy (the browser only talks to Beacon Local).
import { request } from "./api";
import type { StoredSession } from "./session";
import type { QueryResponse, SourceItem } from "./types";

export type Role = "product_owner" | "scrum_master" | "tech_lead" | "developer" | "qa" | "support" | "product" | "security" | "observer";
export const ROLES: Role[] = ["product_owner", "scrum_master", "tech_lead", "developer", "qa", "support", "product", "security", "observer"];

export interface Org {
  id: number;
  name: string;
  plan: string;
  plan_label: string;
  seats: number;
  seats_used: number;
  free_users: number;
  monthly_total: number;
  period_end: number;
  days_left: number;
  expired: boolean;
  github_connected: boolean;
  jira_connected: boolean;
  jira_site: string | null;
  slack_connected: boolean;
}

// Roles that are free: answers without code and no code tools (the server enforces it).
// A person's roles in a project, like tags. Accepts a list or the single role that older sessions carry.
export const roleList = (value: string[] | string | null | undefined): string[] =>
  !value ? [] : Array.isArray(value) ? value : value.split(",").filter(Boolean);
const COLLABORATOR = new Set(["support", "product", "observer"]);
export const isCollaborator = (roles: string[] | string | null) => {
  const list = roleList(roles);
  return list.length > 0 && list.every((r) => COLLABORATOR.has(r));
};

// Graduated price: each paid user costs the price of their band, the same as in the Hub.
export const monthlyTotal = (plans: Plan[], seats: number) =>
  plans.reduce((sum, p) => sum + Math.max(0, Math.min(seats, p.seats) - p.min_users + 1) * p.price_per_user, 0);

export interface Plan {
  id: string;
  label: string;
  min_users: number;
  seats: number;
  price_per_user: number;
}

export interface TeamUser {
  id: number;
  name: string;
  email?: string;
  is_admin?: number;
  github_login: string | null;
  jira_user?: string | null;
  active: number;
  paid?: boolean;
}

export interface Member {
  id: number;
  name: string;
  github_login: string | null;
  role: Role | null;
  roles: Role[];
}

export interface HubProject {
  id: string;
  name: string;
  github_repo: string | null;
  jira_project: string | null;
  role: Role | "admin" | null;
  roles: (Role | "admin")[];
  members: Member[];
}

export interface Invitation {
  code: string;
  email: string;
  created: number;
}

export interface AuditEvent {
  id: number;
  user_name: string | null;
  project_id: string | null;
  action: string;
  detail: string | null;
  source: "hub" | "local";
  ts: number;
}

export interface Issue {
  id: string;
  ref: string;
  source: "github" | "jira";
  number?: number;
  title: string;
  body: string;
  state: string;
  url: string;
  author: string | null;
  assignees: string[];
  labels: string[];
  updated_at: string | null;
  comments: number;
}

export interface Commit {
  sha: string;
  message: string;
  author: string;
  login?: string | null;
  date: string;
  url: string;
  issues: number[];
}

export interface StartIssueResponse extends QueryResponse {
  issue: { id: string; ref: string; source: string; title: string; url: string; labels: string[] };
}

export type BoardColumn = "todo" | "doing" | "done";

export interface BoardCard extends Issue {
  column: BoardColumn;
}

export interface Board {
  source: "github" | "jira";
  where: string;
  type: "scrum" | "kanban";
  board?: string;
  sprint: { name: string; start: string | null; end: string | null; goal: string; url?: string | null } | null;
  issues: BoardCard[];
  backlog: BoardCard[];
  columns: Record<BoardColumn, BoardCard[]>;
  summary: { todo: number; doing: number; done: number; total: number; progress: number; backlog: number; days_left: number | null };
}

export interface IssuesResponse {
  source: "github" | "jira";
  where: string;
  issues: Issue[];
  needs_login?: boolean;
  person?: string | null;
}

export interface Experts {
  files: { path: string; commits: number; authors: { name: string; commits: number }[] }[];
  overall: { name: string; commits: number; last: string | null }[];
}

export interface InstanceStatus {
  registered: boolean;
  revoked: boolean;
  lease_exp: number | null;
  blocked: string | null;
}

export interface Installation {
  id: string;
  name: string;
  user_id: number | null;
  user_name: string | null;
  created: number;
  last_seen: number | null;
  revoked: number;
  wiped: number;
  version: string | null;
}

export interface IssueCode {
  ref: string;
  commits: { sha: string; author: string; date: string; message: string; files: string[] }[];
  files: { path: string; commits: number }[];
}

export interface RelatedIssue {
  similarity: number;
  id: string;
  ref: string;
  title: string;
  url: string;
  state: string;
  source: string;
}

export interface ImpactRef {
  name: string;
  file_path: string;
  start_line: number;
  end_line: number;
  via?: string;
}

export interface ErrorFrame {
  path: string;
  line: number;
  func: string | null;
  file_path: string | null;
  name: string | null;
}

export interface ReviewFunction {
  name: string;
  file_path: string;
  new: boolean;
  callers: number;
  tests: string[];
  tested_in_change: boolean;
  missing_test: boolean;
}

export interface PreReview {
  base: string;
  base_sha: string;
  branch: string;
  files: { path: string; old_path: string | null; status: string; added: number; removed: number; test: boolean }[];
  commits: { sha: string; author: string; subject: string; issues: string[] }[];
  functions: ReviewFunction[];
  missing_tests: ReviewFunction[];
  tests_to_run: string[];
  verified_answers: { id: string; question: string; reviewer: string; files: string[] }[];
  verified_docs: { file_path: string; status: string; reviewer?: string }[];
  reviewers: { name: string; commits: number }[];
  issues: string[];
  description: string;
}

export interface ErrorExplanation {
  message: string;
  frames: ErrorFrame[];
  in_project: boolean;
  explanation: string;
  sources: SourceItem[];
  experts: { name: string; commits: number }[];
}

export interface HistoryCommit {
  sha: string;
  lines: number;
  author: string;
  date: string;
  subject: string;
  body: string;
  issues: string[];
}

export interface CodeHistory {
  file_path: string;
  start_line: number;
  end_line: number;
  name: string;
  lines: number;
  commits: HistoryCommit[];
  created: { sha: string; author: string; date: string; subject: string; issues: string[] } | null;
  shallow: boolean;
  explanation: string;
  other_definitions: { file_path: string; start_line: number }[];
  issues: { ref: string; title: string; url: string; state: string }[];
}

export interface Standup {
  draft: string;
  since: string;
  local_commits: { sha: string; date: string; message: string; files: string[]; issues: string[] }[];
  remote_commits: number;
}

export interface Impact {
  targets: { target: string; definitions: ImpactRef[]; callers: ImpactRef[]; indirect: ImpactRef[]; tests: ImpactRef[]; untested: boolean }[];
  files: string[];
  experts?: { name: string; commits: number }[];
  docs?: { file_path: string; status: string; reviewer?: string }[];
}

export interface KnowledgeModule {
  module: string;
  files: number;
  commits: number;
  people: number;
  bus_factor: number;
  risk: "alto" | "medio" | "bajo";
  tests: number;
  experts: { name: string; commits: number }[];
  last: string | null;
  /** Files of the module with verified knowledge. */
  verified?: number;
  /** Known by one person and with nothing verified. */
  unprotected?: boolean;
}

export interface KnowledgeMap {
  modules: KnowledgeModule[];
  project_bus_factor: number;
  people: number;
  unprotected?: number;
}

export interface KnowledgeStats {
  answers: number;
  answers_pending: number;
  docs: number;
  docs_verified: number;
  docs_pending: number;
  reuses: number;
  answers_reused: number;
  queue: number;
  rechecks: number;
  median_review_hours: number | null;
  decisions: number;
}

export interface Decision {
  id: string;
  ts: number;
  title: string;
  why: string;
  link: string;
  files: string[];
  author: string;
}

export interface SprintSummary {
  days: number;
  commits: number;
  authors: { name: string; commits: number }[];
  modules: { module: string; changes: number }[];
  issues: { issue: string; commits: { sha: string; author: string; date: string; message: string }[] }[];
}

export interface InsightRow {
  module: string;
  questions: number;
  no_info: number;
  no_info_rate: number;
  docs: number;
  verified: number;
  verified_rate: number;
}

export interface Insights {
  questions: number;
  no_info: number;
  gaps: InsightRow[];
  radar: InsightRow[];
}

export interface VerifiedAnswerItem {
  id: string;
  question: string;
  answer: string;
  reviewer: string;
  ts: number;
  corrected: boolean;
  valid: boolean;
  stale_files: string[];
}

export interface FeedbackItem {
  id: string;
  ts: number;
  vote: "up" | "down";
  question: string;
  answer: string;
  sources: { file_path: string; chunk_type: string; name: string; start_line: number; end_line: number }[];
  comments: string[];
  count: number;
  /** Files that changed since this answer was verified: it is back for the tech lead to check. */
  recheck?: string[];
}

export interface FeedbackQueue {
  to_fix: FeedbackItem[];
  to_verify: FeedbackItem[];
  totals: { up: number; down: number; resolved: number };
}

export interface FollowedFile {
  file_path: string;
  since: number;
  reason: string;
  changes: { sha: string; author: string; date: string; subject: string }[];
}

export interface FollowStatus {
  files: FollowedFile[];
  changed: number;
}

export interface OnboardingRoute {
  files: {
    file_path: string;
    callers: number;
    purpose: string;
    key_functions: { name: string; callers: number }[];
    experts: { name: string; commits: number }[];
  }[];
  issues: {
    id: string;
    ref: string;
    title: string;
    url: string;
    labels: string[];
    easy_label: boolean;
    callers: number | null;
    radius: "small" | "medium" | "large" | "unknown";
    files: string[];
    functions: string[];
  }[];
  glossary: string;
  has_overview: boolean;
}

const json = (body: unknown) => ({ body: JSON.stringify(body) });

export const hub = {
  status: () =>
    request<{ mode: "team" | "standalone"; hub_url: string | null; portal_url?: string | null; edition?: string; instance?: InstanceStatus }>("/auth/status"),
  registerInstance: (name: string, personal: boolean) =>
    request<{ status: string; instance_id: string }>("/auth/instance", { method: "POST", ...json({ name, personal }) }),
  instances: () => request<{ instances: Installation[] }>("/hub/instances"),
  revokeInstance: (id: string) => request<{ status: string }>(`/hub/instances/${id}/revoke`, { method: "POST" }),
  login: (email: string, password: string) =>
    request<StoredSession>("/hub/auth/login", { method: "POST", ...json({ email, password }) }),
  signup: (body: { org_name: string; name: string; email: string; password: string }) =>
    request<StoredSession>("/hub/signup", { method: "POST", ...json(body) }),
  acceptInvitation: (body: { code: string; name: string; password: string }) =>
    request<StoredSession>("/hub/invitations/accept", { method: "POST", ...json(body) }),
  refresh: () => request<StoredSession>("/hub/auth/refresh", { method: "POST" }),

  org: () => request<Org>("/hub/org"),
  plans: () => request<{ plans: Plan[]; trial_days: number }>("/hub/plans"),
  choosePlan: (seats: number) => request<StoredSession>("/hub/org/plan", { method: "POST", ...json({ seats }) }),
  setGitHubToken: (token: string) => request<{ github_connected: boolean }>("/hub/org/github", { method: "PUT", ...json({ token }) }),
  setJira: (site: string, email: string, token: string) =>
    request<{ jira_connected: boolean }>("/hub/org/jira", { method: "PUT", ...json({ site, email, token }) }),
  setSlack: (webhook: string) => request<{ slack_connected: boolean }>("/hub/org/slack", { method: "PUT", ...json({ webhook }) }),
  testSlack: () => request<{ status: string }>("/hub/org/slack/test", { method: "POST" }),

  users: () => request<{ users: TeamUser[] }>("/hub/users"),
  patchUser: (id: number, body: Partial<{ github_login: string; jira_user: string; is_admin: boolean; active: boolean }>) =>
    request<{ status: string }>(`/hub/users/${id}`, { method: "PATCH", ...json(body) }),
  invitations: () => request<{ invitations: Invitation[] }>("/hub/invitations"),
  invite: (email: string) => request<{ code: string; email: string }>("/hub/invitations", { method: "POST", ...json({ email }) }),
  revokeInvitation: (code: string) => request<{ status: string }>(`/hub/invitations/${code}`, { method: "DELETE" }),

  projects: () => request<{ projects: HubProject[] }>("/hub/projects"),
  createProject: (body: { id: string; name: string; github_repo?: string; jira_project?: string }) =>
    request<HubProject>("/hub/projects", { method: "POST", ...json(body) }),
  patchProject: (id: string, body: { github_repo?: string; jira_project?: string; name?: string }) =>
    request<{ status: string }>(`/hub/projects/${id}`, { method: "PATCH", ...json(body) }),
  deleteProject: (id: string) => request<{ status: string }>(`/hub/projects/${id}`, { method: "DELETE" }),
  setMember: (projectId: string, userId: number, roles: Role[]) =>
    request<{ status: string }>(`/hub/projects/${projectId}/members/${userId}`, { method: "PUT", ...json({ roles }) }),
  board: (projectId: string) => request<Board>(`/hub/projects/${projectId}/board`),
  boardToSlack: (projectId: string) => request<{ status: string }>(`/hub/projects/${projectId}/board/slack`, { method: "POST" }),
  removeMember: (projectId: string, userId: number) =>
    request<{ status: string }>(`/hub/projects/${projectId}/members/${userId}`, { method: "DELETE" }),

  audit: (projectId?: string) =>
    request<{ events: AuditEvent[] }>(`/hub/audit${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),

  issues: (projectId: string, filter: "mine" | "all" | number) => {
    const qs = filter === "mine" ? "?mine=true" : filter === "all" ? "" : `?assignee_id=${filter}`;
    return request<IssuesResponse>(`/hub/projects/${projectId}/issues${qs}`);
  },
  activity: (projectId: string, assigneeId?: number) =>
    request<{ repo: string; commits: Commit[]; needs_login?: boolean }>(
      `/hub/projects/${projectId}/github/activity${assigneeId !== undefined ? `?assignee_id=${assigneeId}` : ""}`,
    ),
  githubPeople: (projectId: string, names: string[]) =>
    request<{ logins: Record<string, string | null> }>(`/hub/projects/${projectId}/github/people`, { method: "POST", ...json({ names }) }),
  comment: (projectId: string, ref: string, body: string) =>
    request<{ url: string }>(`/hub/projects/${projectId}/issues/${encodeURIComponent(ref)}/comment`, { method: "POST", ...json({ body }) }),
  shareSlack: (projectId: string, text: string) =>
    request<{ status: string }>(`/hub/projects/${projectId}/slack`, { method: "POST", ...json({ text }) }),
  experts: (projectId: string, paths: string[]) =>
    request<Experts>(`/projects/${projectId}/experts?${paths.map((p) => `path=${encodeURIComponent(p)}`).join("&")}`),
  closedIssues: (projectId: string) => request<IssuesResponse>(`/hub/projects/${projectId}/issues?state=closed`),
  planIssue: (projectId: string, ref: string, language: string) =>
    request<StartIssueResponse>(`/projects/${projectId}/issues/${encodeURIComponent(ref)}/plan`, { method: "POST", ...json({ language }) }),
  issueCode: (projectId: string, ref: string) => request<IssueCode>(`/projects/${projectId}/issues/${encodeURIComponent(ref)}/code`),
  related: (projectId: string, issue: Issue, candidates: Issue[]) =>
    request<{ related: RelatedIssue[] }>(`/projects/${projectId}/issues/related`, { method: "POST", ...json({ issue, candidates }) }),
  impact: (projectId: string, targets: string[]) => request<Impact>(`/projects/${projectId}/impact`, { method: "POST", ...json({ targets }) }),
  qaPlan: (projectId: string, targets: string[], issue: Issue | null, language: string) =>
    request<{ impact: Impact; plan: string }>(`/projects/${projectId}/qa-plan`, { method: "POST", ...json({ targets, issue, language }) }),
  handover: (projectId: string, body: { person: string; git_author?: string; issues: Issue[]; commits: Commit[]; language: string }) =>
    request<{ summary: string; local_commits: { date: string; message: string; files: string[] }[] }>(`/projects/${projectId}/handover`, {
      method: "POST",
      ...json(body),
    }),
  explainError: (projectId: string, trace: string, language: string) =>
    request<ErrorExplanation>(`/projects/${projectId}/explain-error`, { method: "POST", ...json({ trace, language }) }),
  why: (projectId: string, body: { name?: string; file_path?: string; start_line?: number; end_line?: number; language: string }) =>
    request<CodeHistory>(`/projects/${projectId}/why`, { method: "POST", ...json(body) }),
  standup: (projectId: string, body: { person: string; git_author?: string; issues: Issue[]; commits: Commit[]; language: string }) =>
    request<Standup>(`/projects/${projectId}/standup`, { method: "POST", ...json(body) }),
  review: (projectId: string, body: { base?: string; language: string }) =>
    request<PreReview>(`/projects/${projectId}/review`, { method: "POST", ...json(body) }),
  knowledge: (projectId: string) => request<KnowledgeMap>(`/projects/${projectId}/knowledge`),
  summary: (projectId: string, days: number) => request<SprintSummary>(`/projects/${projectId}/summary?days=${days}`),
  insights: (projectId: string) => request<Insights>(`/projects/${projectId}/insights`),
  onboarding: (projectId: string, body: { issues: Issue[]; language: string }) =>
    request<OnboardingRoute>(`/projects/${projectId}/onboarding`, { method: "POST", ...json(body) }),
  follows: (projectId: string) => request<FollowStatus>(`/projects/${projectId}/follows`),
  follow: (projectId: string, file_path: string) =>
    request<{ status: string }>(`/projects/${projectId}/follows`, { method: "POST", ...json({ file_path }) }),
  unfollow: (projectId: string, file_path: string) =>
    request<{ status: string }>(`/projects/${projectId}/follows?file_path=${encodeURIComponent(file_path)}`, { method: "DELETE" }),
  followsSeen: (projectId: string, file_path?: string) =>
    request<{ status: string }>(`/projects/${projectId}/follows/seen`, { method: "POST", ...json({ file_path }) }),
  sendFeedback: (projectId: string, body: { vote: "up" | "down"; question: string; answer: string; sources: unknown[]; comment: string }) =>
    request<{ id: string; count: number }>(`/projects/${projectId}/feedback`, { method: "POST", ...json(body) }),
  feedbackQueue: (projectId: string) => request<FeedbackQueue>(`/projects/${projectId}/feedback`),
  resolveFeedback: (projectId: string, id: string, outcome: "verified" | "dismissed") =>
    request<{ status: string }>(`/projects/${projectId}/feedback/${id}/resolve`, { method: "POST", ...json({ outcome }) }),
  verifyAnswer: (projectId: string, body: { question: string; answer: string; sources: unknown[]; corrected: boolean }) =>
    request<unknown>(`/projects/${projectId}/answers/verify`, { method: "POST", ...json(body) }),
  knowledgeStats: (projectId: string) => request<KnowledgeStats>(`/projects/${projectId}/knowledge/stats`),
  decisions: (projectId: string) => request<{ decisions: Decision[] }>(`/projects/${projectId}/decisions`),
  addDecision: (projectId: string, body: { title: string; why: string; link: string; files: string[] }) =>
    request<Decision>(`/projects/${projectId}/decisions`, { method: "POST", ...json(body) }),
  deleteDecision: (projectId: string, id: string) => request<{ status: string }>(`/projects/${projectId}/decisions/${id}`, { method: "DELETE" }),
  verifiedAnswers: (projectId: string) => request<{ answers: VerifiedAnswerItem[] }>(`/projects/${projectId}/answers`),
  deleteVerifiedAnswer: (projectId: string, id: string) => request<{ status: string }>(`/projects/${projectId}/answers/${id}`, { method: "DELETE" }),
  startIssue: (projectId: string, ref: string, language: string) =>
    request<StartIssueResponse>(`/projects/${projectId}/issues/${encodeURIComponent(ref)}/start`, { method: "POST", ...json({ language }) }),
};
