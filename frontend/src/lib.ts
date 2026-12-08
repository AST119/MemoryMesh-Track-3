import type { Status } from "./types";

export const statusMeta: Record<string, { label: string; tone: string; hint: string }> = {
  active: { label: "Active", tone: "moss", hint: "Currently asserted and inside its validity window." },
  historical: { label: "Historical", tone: "cobalt", hint: "Was valid; no longer the current truth." },
  superseded: { label: "Superseded", tone: "amber", hint: "Replaced by a newer fact." },
  disputed: { label: "Disputed", tone: "vermilion", hint: "Reliable facts disagree and need a human." },
  rejected: { label: "Rejected", tone: "vermilion", hint: "Failed the confidence or source-trust gate." },
  future: { label: "Future", tone: "violet", hint: "Becomes valid from a future date." },
  needs_review: { label: "Needs review", tone: "vermilion", hint: "Blocked until a person approves a resolution." },
  merged: { label: "Merged", tone: "moss", hint: "Duplicate evidence was folded into this fact." },
};

export const decisionMeta: Record<string, { label: string; tone: string }> = {
  REPLACE: { label: "Replaced", tone: "amber" },
  MODIFY: { label: "Refined", tone: "cobalt" },
  COEXIST: { label: "Coexists", tone: "moss" },
  REJECT: { label: "Rejected", tone: "vermilion" },
  REVIEW: { label: "Needs review", tone: "vermilion" },
  MERGE: { label: "Merged", tone: "moss" },
  CREATE: { label: "Created", tone: "moss" },
  ERROR: { label: "Error", tone: "vermilion" },
};

export const edgeMeta: Record<string, { label: string; color: string; dash?: string }> = {
  contradicts: { label: "contradicts", color: "#C2452D" },
  supersedes: { label: "supersedes", color: "#A7782C" },
  superseded_by: { label: "superseded by", color: "#A7782C", dash: "4 4" },
  temporal_next: { label: "next in time", color: "#2B5EA7" },
  depends_on: { label: "depends on", color: "#6E7A8F", dash: "2 5" },
  same_entity: { label: "same entity", color: "#6E7A8F" },
  derived_from: { label: "derived from", color: "#4F6B4A", dash: "2 4" },
};

export function formatDate(value?: string | null): string {
  if (!value) return "present";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function relativeTime(value?: string | null): string {
  if (!value) return "unknown";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  if (Math.abs(seconds) < 60) return `${Math.abs(seconds)}s ${seconds >= 0 ? "ago" : "ahead"}`;
  const minutes = Math.round(seconds / 60);
  if (Math.abs(minutes) < 60) return `${Math.abs(minutes)}m ${minutes >= 0 ? "ago" : "ahead"}`;
  const hours = Math.round(minutes / 60);
  if (Math.abs(hours) < 48) return `${Math.abs(hours)}h ${hours >= 0 ? "ago" : "ahead"}`;
  return formatDate(value);
}

export function percent(value: number, digits = 0): string {
  return `${value.toFixed(digits)}%`;
}

export function windowLabel(validFrom: string, validUntil: string | null, status: Status): string {
  if (status === "future") return `Opens ${formatDate(validFrom)}`;
  return `${formatDate(validFrom)} — ${validUntil ? formatDate(validUntil) : "open"}`;
}

export function windowProgress(validFrom: string, validUntil: string | null): number {
  const start = new Date(validFrom).getTime();
  const end = validUntil ? new Date(validUntil).getTime() : Date.now();
  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) return 100;
  return Math.min(100, Math.max(4, ((Date.now() - start) / (end - start)) * 100));
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}

export function shortId(id: string): string {
  return id.length > 22 ? `${id.slice(0, 20)}…` : id;
}
