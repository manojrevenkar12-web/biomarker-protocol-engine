"use client";
import { useState } from "react";
import type { Biomarker } from "@/shared/types";
import { value } from "@/shared/format";
import styles from "./strip.module.css";

const W = 260;
const H = 22;

export function status(b: Biomarker): "out" | "suboptimal" | "ok" | "missing" {
  const v = b.series[b.series.length - 1];
  if (v == null) return "missing";
  if (v < b.ref[0] || v > b.ref[1]) return "out";
  if (v < b.optimal[0] || v > b.optimal[1]) return "suboptimal";
  return "ok";
}

/** One biomarker on its own scale: the reference band, the optimal band inside it, earlier panels as rings and today as a dot. */
export function BiomarkerStrip({ b }: { b: Biomarker }) {
  const [hover, setHover] = useState(false);
  // The scale is set by the ranges, not by the values, so one extreme result cannot squash the bands.
  // A value beyond the scale sits at the edge as an arrow.
  const lo0 = Math.min(b.ref[0], b.optimal[0]);
  const hi0 = Math.max(b.ref[1], b.optimal[1]);
  const span = hi0 - lo0 || 1;
  const lo = Math.max(0, lo0 - 0.45 * span);
  const hi = hi0 + 0.45 * span;
  const x = (v: number) => 8 + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (W - 16);
  const beyond = (v: number) => (v > hi ? 1 : v < lo ? -1 : 0);
  const latest = b.series[b.series.length - 1];
  const earlier = b.series.slice(0, -1).filter((v): v is number => v != null);
  const s = status(b);
  const label = `${b.name}: ${latest == null ? "not reported" : `${value(latest)} ${b.unit}`}; reference ${value(b.ref[0])}–${value(b.ref[1])}, optimal ${value(b.optimal[0])}–${value(b.optimal[1])}`
    + (earlier.length ? `; earlier ${earlier.map(value).join(", ")}` : "");
  return (
    <li className={styles.row} data-status={s} onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)} onFocus={() => setHover(true)} onBlur={() => setHover(false)} tabIndex={0} aria-label={label}>
      <span className={styles.name}>{b.name}</span>
      <span className={styles.value}>{latest == null ? "–" : value(latest)} <span className={styles.unit}>{b.unit}</span></span>
      <svg className={styles.svg} viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
        <rect x={x(b.ref[0])} y={4} width={Math.max(x(b.ref[1]) - x(b.ref[0]), 2)} height={H - 8} rx={4} className={styles.ref} />
        <rect x={x(Math.max(b.optimal[0], b.ref[0]))} y={7} width={Math.max(x(Math.min(b.optimal[1], b.ref[1])) - x(Math.max(b.optimal[0], b.ref[0])), 2)} height={H - 14} rx={3} className={styles.opt} />
        {earlier.map((v, i) => beyond(v) === 0 ? <circle key={i} cx={x(v)} cy={H / 2} r={3.5} className={styles.earlier} /> : null)}
        {latest != null && (beyond(latest) === 0
          ? <circle cx={x(latest)} cy={H / 2} r={5} className={styles.dot} />
          : <path d={beyond(latest) > 0 ? `M${W - 12} 4 L${W - 2} ${H / 2} L${W - 12} ${H - 4} Z` : `M12 4 L2 ${H / 2} L12 ${H - 4} Z`} className={styles.dot} />)}
      </svg>
      {hover && (
        <span className={styles.tip} role="tooltip">
          Reference {value(b.ref[0])}–{value(b.ref[1])}, optimal {value(b.optimal[0])}–{value(b.optimal[1])} {b.unit}
          {earlier.length ? <>. Earlier: {earlier.map(value).join(", ")}</> : null}
        </span>
      )}
    </li>
  );
}
