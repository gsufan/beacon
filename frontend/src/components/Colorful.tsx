// Small colored elements: avatars (GitHub photo when the login is known, initials otherwise), Scrum role badges and labels.
import { useState } from "react";

const PALETTE = [1, 2, 3, 4, 5, 6];

export function colorOf(text: string): number {
  let h = 0;
  for (const ch of text) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

export function Avatar({ name, size = 28, login }: { name: string; size?: number; login?: string | null }) {
  const [failed, setFailed] = useState(false);
  if (login && !failed) {
    return (
      <img
        src={`https://avatars.githubusercontent.com/${encodeURIComponent(login)}?s=${Math.round(size * 2)}`}
        alt=""
        aria-hidden="true"
        width={size}
        height={size}
        loading="lazy"
        onError={() => setFailed(true)}
        className="inline-block shrink-0 rounded-full bg-line object-cover"
        style={{ width: size, height: size }}
      />
    );
  }
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join("");
  const c = colorOf(name);
  return (
    <span
      aria-hidden="true"
      className="inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white"
      style={{ width: size, height: size, fontSize: size * 0.4, background: `var(--c${c})` }}
    >
      {initials || "?"}
    </span>
  );
}

const ROLE_COLOR: Record<string, number> = {
  admin: 5, product_owner: 2, scrum_master: 3, tech_lead: 4, developer: 1, qa: 6, support: 2, product: 3, security: 5, observer: 6,
};

export function RoleBadge({ role, label }: { role: string; label: string }) {
  const c = ROLE_COLOR[role] ?? 6;
  return (
    <span
      className="inline-flex items-center rounded-full px-2 py-px text-[11px] font-semibold"
      style={{ background: `var(--c${c}-tint)`, color: `var(--c${c})` }}
    >
      {label}
    </span>
  );
}

export function LabelChip({ text }: { text: string }) {
  const c = colorOf(text);
  return (
    <span className="rounded-full px-2 py-px text-[11px] font-medium" style={{ background: `var(--c${c}-tint)`, color: `var(--c${c})` }}>
      {text}
    </span>
  );
}
