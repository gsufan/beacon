import { createContext, useContext, useEffect, useState } from "react";
import { useLanguage } from "./LanguageSelector";
import { api } from "../lib/api";
import type { Project } from "../lib/types";

interface ProjectContextValue {
  projects: Project[];
  projectId: string | null;
  setProjectId: (id: string) => void;
  reloadProjects: () => void;
  loaded: boolean;
}

const ProjectContext = createContext<ProjectContextValue | null>(null);

export function ProjectProvider({ children }: { children: React.ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [projectId, setProjectIdState] = useState<string | null>(
    () => localStorage.getItem("beacon:projectId")
  );

  const reloadProjects = () => {
    api.listProjects().then((list) => {
      setProjects(list);
      setLoaded(true);
      // A remembered project that no longer exists (or belongs to another installation on the same port) falls back to the first one.
      const remembered = localStorage.getItem("beacon:projectId");
      if (list.length > 0 && !list.some((p) => p.id === remembered)) {
        setProjectId(list[0].id);
      }
    }).catch(() => {
      setProjects([]);
      setLoaded(true);
    });
  };

  useEffect(() => {
    reloadProjects();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setProjectId = (id: string) => {
    localStorage.setItem("beacon:projectId", id);
    setProjectIdState(id);
  };

  return (
    <ProjectContext.Provider value={{ projects, projectId, setProjectId, reloadProjects, loaded }}>
      {children}
    </ProjectContext.Provider>
  );
}

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error("useProject debe usarse dentro de ProjectProvider");
  return ctx;
}

// Indexed chunk count for the current project; null while unknown.
export function useChunkCount(refreshKey?: string) {
  const { projectId } = useProject();
  const [count, setCount] = useState<number | null>(null);

  useEffect(() => {
    setCount(null);
    if (!projectId) return;
    let cancelled = false;
    api
      .health(projectId)
      .then((res) => !cancelled && setCount(res.total_chunks_indexados))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [projectId, refreshKey]);

  return count;
}

export function ProjectSelector({ id }: { id?: string }) {
  const { projects, projectId, setProjectId, loaded } = useProject();
  const { t } = useLanguage();
  return (
    <select
      id={id}
      value={projectId ?? ""}
      onChange={(e) => setProjectId(e.target.value)}
      className="h-9 w-full rounded-lg border border-line-strong bg-surface px-2 text-sm font-semibold text-ink"
    >
      {projects.length === 0 && <option value="">{loaded ? t("no_projects") : t("work_loading")}</option>}
      {projects.map((p) => (
        <option key={p.id} value={p.id}>
          {p.name}
        </option>
      ))}
    </select>
  );
}
