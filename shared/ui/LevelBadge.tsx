import { LEVEL } from "@/shared/format";
import styles from "./level.module.css";

const ICON: Record<string, string> = { urgent: "M8 1.5 15 14H1L8 1.5Zm0 4v4m0 2v.5", physician: "M8 1.5a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13Zm0 3v4.5m0 2v.5", none: "M3 8.5 6.5 12 13 4.5" };

/** Escalation level: icon + words + colour, so it never depends on colour alone. */
export function LevelBadge({ level, compact = false }: { level: string; compact?: boolean }) {
  return (
    <span className={`${styles.badge} ${styles[level]}`} data-level={level}>
      <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d={ICON[level]} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
      {compact ? null : LEVEL[level]}
      {compact ? <span className={styles.sr}>{LEVEL[level]}</span> : null}
    </span>
  );
}
