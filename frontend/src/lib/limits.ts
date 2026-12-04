// Limits of what people type, the same ones the server enforces (src/core/api.py and src/hub/app.py).
export const LIMITS = {
  name: { min: 2, max: 80 },
  instanceName: { min: 2, max: 60 },
  email: 254,
  password: { min: 8, max: 128 },
  inviteCode: 64,
  projectId: 64,
  repoUrl: 500,
  repoPath: 1000,
  token: 500,
  host: 300,
  question: { min: 3, max: 4000 },
  comment: 500,
  decisionTitle: { min: 3, max: 200 },
  decisionWhy: { min: 3, max: 4000 },
  decisionFiles: 50,
  link: 500,
  githubLogin: 39,
  jiraUser: 128,
  trace: { min: 3, max: 20000 },
  whyName: 200,
  filePath: 500,
  base: 120,
  doc: 200000,
  answer: 40000,
  impactTargets: 10,
} as const;

// Shown under a text field when it is close to its limit.
export function nearLimit(length: number, max: number) {
  return length >= max * 0.8;
}
