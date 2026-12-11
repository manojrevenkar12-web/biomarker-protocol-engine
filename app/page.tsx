"use client";
import { MotionConfig, motion } from "motion/react";
import { useState } from "react";
import { CasesPanel } from "@/features/cases/CasesPanel";
import { ReleasePanel } from "@/features/release/ReleasePanel";
import { useJson } from "@/shared/useJson";
import type { Results } from "@/shared/types";
import { ErrorState, Loading } from "@/shared/ui/states";
import styles from "./page.module.css";

const TABS = [{ id: "cases", label: "Review cases" }, { id: "release", label: "Should it ship?" }] as const;

export default function Page() {
  const r = useJson<Results>("/data/results.json");
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("cases");
  return (
    <MotionConfig reducedMotion="user">
      <main>
        <header className={styles.head}>
          <h1 className={styles.h1}>Biomarker protocol engine</h1>
          <p className={styles.sub}>What the engine concluded for each person, the source behind every claim, and whether it is safe to ship.</p>
          <div role="tablist" aria-label="Views" className={styles.tabs}>
            {TABS.map((t) => (
              <button key={t.id} role="tab" aria-selected={tab === t.id} className={styles.tab} onClick={() => setTab(t.id)}>
                {t.label}
                {tab === t.id && <motion.span layoutId="tab-underline" className={styles.underline} transition={{ duration: 0.26, ease: [0.4, 0, 0.2, 1] }} />}
              </button>
            ))}
          </div>
        </header>
        {r.state === "loading" && <Loading label="Loading results" lines={6} />}
        {r.state === "error" && <ErrorState title="The results file did not load" detail={`${r.message}. Run python -m bpe.cli export, then reload.`} onRetry={r.retry} />}
        {r.state === "ready" && <div role="tabpanel">{tab === "cases" ? <CasesPanel data={r.data} /> : <ReleasePanel data={r.data} />}</div>}
      </main>
    </MotionConfig>
  );
}
