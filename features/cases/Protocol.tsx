"use client";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { Claim, Results } from "@/shared/types";
import { motionTokens as m } from "@/shared/tokens";
import styles from "./case.module.css";

/** Findings and protocol steps, each with the document that supports it. Opening a citation shows the passage. */
export function ClaimList({ claims, docs, title, empty }: { claims: Claim[]; docs: Results["docs"]; title: string; empty: string }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section aria-label={title}>
      <h3 className={styles.h3}>{title}</h3>
      {claims.length === 0 ? <p className={styles.muted}>{empty}</p> : (
        <ul className={styles.claims}>
          {claims.map((c) => {
            const doc = c.citation ? docs[c.citation] : undefined;
            const isOpen = open === c.id;
            return (
              <li key={c.id} className={styles.claim}>
                <p className={styles.claimText}>{c.text}</p>
                {doc ? (
                  <button className={styles.cite} aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : c.id)}>
                    {isOpen ? "Hide source" : `Source: ${doc.title}`}
                  </button>
                ) : <span className={styles.noCite}>No source found, held back</span>}
                <AnimatePresence initial={false}>
                  {isOpen && doc && (
                    <motion.blockquote className={styles.passage} initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto", transition: { duration: m.standard, ease: m.easeOut } }}
                      exit={{ opacity: 0, height: 0, transition: { duration: m.quick, ease: m.easeIn } }}>
                      <span className={styles.docId}>{c.citation}</span> {doc.text}
                    </motion.blockquote>
                  )}
                </AnimatePresence>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
