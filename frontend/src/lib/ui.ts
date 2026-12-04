// Shared class names for forms, cards, buttons and tabs.
export const inputClass =
  "h-9 w-full rounded-lg border border-line-strong bg-surface px-3 text-sm outline-none placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/20";
export const cardClass = "rounded-2xl border border-line bg-surface p-5 shadow-card";
export const primaryButton =
  "inline-flex h-9 w-fit items-center justify-center gap-1.5 rounded-[10px] bg-accent px-4 text-sm font-semibold text-accent-on shadow-sm transition hover:opacity-90 disabled:opacity-40";
export const secondaryButton =
  "inline-flex h-8 items-center justify-center gap-1.5 rounded-lg border border-line-strong bg-surface px-3 text-[13px] font-medium text-ink transition hover:border-accent hover:text-accent-ink disabled:opacity-40 disabled:hover:border-line-strong disabled:hover:text-ink";
// Small uppercase label that separates blocks inside a card.
export const subheadClass = "flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted";
// Segmented tabs: the container and one tab.
export const tabListClass = "inline-flex w-fit flex-wrap gap-1 rounded-xl border border-line bg-surface p-1 shadow-card";
export const tabClass = (active: boolean) =>
  `flex h-[34px] items-center gap-1.5 rounded-lg px-3 text-sm font-medium transition ${
    active ? "bg-accent text-accent-on shadow-sm" : "text-ink-2 hover:bg-surface-2 hover:text-ink"
  }`;
export const hintClass = "text-xs leading-snug text-muted";
