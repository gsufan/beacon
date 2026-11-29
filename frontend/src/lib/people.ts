// GitHub logins of people known only by their git name, to show their profile photo. Resolved by the Hub in small
// batches, cached for the session and only in team mode (standalone mode has no Hub).
import { useEffect, useSyncExternalStore } from "react";
import { hub } from "./hub";

let project = "";
let enabled = false;
let version = 0;
const logins = new Map<string, string | null>();
const pending = new Set<string>();
let timer: ReturnType<typeof setTimeout> | undefined;
const listeners = new Set<() => void>();

export function setPeopleProject(projectId: string | null, teamMode: boolean) {
  if ((projectId ?? "") !== project) {
    project = projectId ?? "";
    logins.clear();
    pending.clear();
  }
  enabled = teamMode && !!projectId;
}

async function flush() {
  const p = project;
  const names = [...pending].slice(0, 20);
  names.forEach((n) => pending.delete(n));
  try {
    const r = await hub.githubPeople(p, names);
    if (p !== project) return;
    // Names the Hub could not look up yet (GitHub's search limit) stay unknown and are asked again on the next view.
    names.forEach((n) => {
      if (n in r.logins) logins.set(n, r.logins[n]);
    });
  } catch {
    // Without a Hub answer the initials stay; the names are asked again on the next view.
  }
  version++;
  listeners.forEach((l) => l());
  if (pending.size) timer = setTimeout(flush, 80);
}

function want(name: string) {
  if (!enabled || !name || logins.has(name) || pending.has(name)) return;
  pending.add(name);
  clearTimeout(timer);
  timer = setTimeout(flush, 80);
}

export function useGithubLogin(name: string): string | null {
  useEffect(() => want(name), [name]);
  useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => version,
  );
  return logins.get(name) ?? null;
}
