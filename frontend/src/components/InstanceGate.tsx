import { ServerCog, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { useAuth } from "./AuthProvider";
import { useLanguage } from "./LanguageSelector";
import { ApiError } from "../lib/api";
import { hub } from "../lib/hub";
import { LIMITS } from "../lib/limits";
import { hintClass, inputClass, primaryButton, secondaryButton } from "../lib/ui";

// Full screen when this installation was revoked: its data was already wiped and it no longer serves.
export function InstanceRevoked() {
  const { t } = useLanguage();
  return (
    <div className="flex min-h-screen items-center justify-center bg-ground px-4 text-ink">
      <div className="flex max-w-md flex-col items-center gap-3 rounded-2xl border border-danger-line bg-surface p-8 text-center shadow-xl">
        <ShieldAlert size={36} className="text-danger-ink" />
        <h1 className="font-display text-xl font-semibold">{t("instance_revoked_title")}</h1>
        <p className="text-sm text-ink-2">{t("instance_revoked_body")}</p>
      </div>
    </div>
  );
}

// Banner while this Beacon Local is not registered with the Hub: an administrator registers a shared server; anyone
// can register their own machine as a personal installation (it is wiped if they leave the organization).
export function InstanceRegisterBanner() {
  const { t } = useLanguage();
  const { instance, isAdmin, reloadStatus } = useAuth();
  const [name, setName] = useState("");
  const [personal, setPersonal] = useState(!isAdmin);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  if (!instance || instance.registered) return null;
  const expanded = open || !!instance.blocked;
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await hub.registerInstance(name, personal);
      await reloadStatus();
      window.location.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="flex flex-col gap-3 border-b border-line bg-accent-tint px-8 py-3 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <ServerCog size={18} className="shrink-0 text-accent-ink" aria-hidden="true" />
        <p className="min-w-0 flex-1">
          <span className="font-semibold text-accent-ink">{t("instance_register_title")}</span>
          {!expanded && <span className="text-ink-2"> · {instance.blocked ?? t("instance_register_body")}</span>}
        </p>
        {!expanded && (
          <button type="button" className={secondaryButton} onClick={() => setOpen(true)}>
            {t("instance_register")}
          </button>
        )}
      </div>
      {expanded && (
        <>
          <p className="text-ink-2">{instance.blocked ?? t("instance_register_body")}</p>
          <div className="flex flex-wrap items-center gap-2">
            <input
              className={`${inputClass} max-w-xs`}
              required
              autoFocus
              minLength={LIMITS.instanceName.min}
              maxLength={LIMITS.instanceName.max}
              aria-label={t("instance_name")}
              aria-describedby="instance-name-hint"
              placeholder={t("instance_name_placeholder")}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            {isAdmin && (
              <label className="flex items-center gap-1.5 text-[13px]">
                <input type="checkbox" checked={personal} onChange={(e) => setPersonal(e.target.checked)} /> {t("instance_personal")}
              </label>
            )}
            <button type="submit" className={primaryButton} disabled={busy}>
              {t("instance_register")}
            </button>
            {!instance.blocked && (
              <button type="button" className="text-[13px] text-muted hover:text-ink" onClick={() => setOpen(false)}>
                {t("settings_cancel")}
              </button>
            )}
          </div>
          <p id="instance-name-hint" className={hintClass}>{t("hint_instance_name")}</p>
          {error && <p className="text-danger-ink">{error}</p>}
        </>
      )}
    </form>
  );
}
