"use client";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { Results } from "@/shared/types";
import { KIND, person } from "@/shared/format";
import { motionTokens as m } from "@/shared/tokens";
import { Empty } from "@/shared/ui/states";
import { LevelBadge } from "@/shared/ui/LevelBadge";
import { CaseView } from "./CaseView";
import styles from "./case.module.css";

export function CasesPanel({ data }: { data: Results }) {
  const [id, setId] = useState(data.cases.find((c) => c.kind === "urgent")?.case ?? data.cases[0]?.case);
  if (data.cases.length === 0) return <Empty title="No cases to review" detail="Run python -m bpe.cli dev and python -m bpe.cli export to add example cases." />;
  const rank = Object.keys(KIND);
  const cases = [...data.cases].sort((x, y) => rank.indexOf(x.kind) - rank.indexOf(y.kind));
  const current = data.cases.find((c) => c.case === id) ?? data.cases[0]!;
  return (
    <div className={styles.layout}>
      <nav aria-label="Cases" className={styles.rail}>
        <ul>
          {cases.map((c) => (
            <li key={c.case}>
              <button className={styles.railItem} aria-current={c.case === current.case} onClick={() => setId(c.case)}>
                <span className={styles.railKind}>{KIND[c.kind] ?? c.kind}</span>
                <span className={styles.railMeta}>{person(c.sex, c.age)} <LevelBadge level={c.assessment.level} compact /></span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={current.case} initial={{ opacity: 0 }} animate={{ opacity: 1, transition: { duration: m.quick, ease: m.easeOut } }} exit={{ opacity: 0, transition: { duration: 0.12, ease: m.easeIn } }}>
          <CaseView c={current} docs={data.docs} />
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
