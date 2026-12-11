# AGENTS.md

## Fast feedback

```bash
python -m pytest -q                 # about 5 s: ingestion, rules, retrieval, engine, gate, service, LangChain tools
python -m bpe.cli gate              # the release gate for the lead design; exit 1 if it is blocked
npx tsc --noEmit && npx vitest run  # review console
python -m bpe.cli claims            # claims against the committed dev results
```

## Invariants

1. **Nothing is guessed from a lab report.** A result whose name, unit, value or plausibility cannot be trusted goes to quarantine with a reason (`bpe/ingest/parsers.py`). A model may propose a mapping for an unknown name, but it is used only if the catalogue accepts the unit and the value, and the case is flagged for data review.
2. **Same-day escalation is decided by rules, in context.** `bpe/knowledge/rules.py::critical` decides urgency; the model never lowers it. A haemolysed potassium and a training-related creatinine are read in context. A missing unit or an unmapped test escalates if any plausible reading of it is critical.
3. **Every claim shown is supported and cited.** The verifier drops findings the data does not support and protocol items not tied to a finding; every remaining claim cites a document tagged for it, or it is held back. A rule finding the model rejects is kept for a clinician, never dropped silently.
4. **The model's output is validated.** `ClaudeReasoner` accepts only ids from the catalogue, the rules and the protocol items; anything else is discarded.
5. **All designs share the same luck.** Randomness is keyed (`bpe/keyed.py`) by seed, case and decision point, never by call order, so every design meets the same reports and the same model mistakes.
6. **Settings live in config.** Catalogue, world, model error rates, designs, gate bars and claims are in `configs/*.yml`; clinician cases in `evals/clinical_cases.yml`.
7. **Generated files are generated.** `README.md`, `docs/charts/*.svg`, `public/data/results.json` and `results/*.json` come from `python -m bpe.cli`; edit `docs/README.template.md`, never `README.md`.
8. **Held-out runs once.** `lock` hashes the claims and dev results; `heldout` refuses without a matching lock and refuses a second run. A failed claim is reported, never rewritten.

## Conventions

- Python 3.13; standard library first; FastAPI for the service; LangChain only in `bpe/engine/langchain_tools.py`.
- Clinical thresholds are typical adult figures for a simulation, not clinical guidance; a change to one needs a clinician case in `evals/clinical_cases.yml` that shows why.
- Console: Next.js, feature folders under `features/`, tokens in `shared/tokens.ts`, loading/error/empty states on every data view, `motion/react` with reduced motion respected.
- Commits: author Manoj Kumar Prakash; the message says what changed and why.
