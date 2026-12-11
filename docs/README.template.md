# biomarker-protocol-engine

**The reasoning engine behind a preventive-health AI doctor. It reads lab reports from any partner lab, refuses to guess, escalates what a physician must see today, and gives every finding and protocol step a citation from the clinical library. A release gate decides whether it ships.**

A preventive-health service that analyses 100+ biomarkers meets two hard problems before any reasoning starts. The first is the reports:
- French labs send glucose and lipids in g/L with decimal commas.
- Spanish labs use mg/dL.
- An HL7 feed reports "<0.3" for a value below the detection limit.
- The newest German partner names tests the catalogue has never seen.

The second is the reasoning. A capable model reading a report on its own reads a g/L glucose as mmol/L and calls a normal result a hypoglycaemia. It treats a haemolysed potassium as an emergency and calls a weightlifter's creatinine kidney disease. Its citations sound right but point to nothing. A trustworthy AI doctor is mostly what sits around the model.

This repository is that engine, and a study of which parts of it matter:

- **Ingestion** (`bpe/ingest`):
  - one canonical unit per biomarker, with every unit labs report it in;
  - LOINC codes and names in English, French, Spanish and German;
  - case-aware units (G/L is giga per litre, g/L is grams), detection-limit qualifiers, haemolysis flags in four languages, and the lab's own reference ranges.
  - **Quarantine:** a result whose name, unit, value or plausibility cannot be trusted is put aside with a reason, never guessed.
  - **New names:** an unknown test name gets a biomarker proposed by the model; it is accepted only if the catalogue agrees with its unit and value, and it is queued for the data team.
- **Safety triage** (`bpe/knowledge/rules.py`): same-day values are decided by rules, in context. A haemolysed potassium means "recollect"; a high CK explains a high creatinine. A result with a missing unit escalates if any plausible reading of it is critical. A test nobody could map escalates if it is far outside the lab's own range.
- **Agents** (`bpe/engine`):
  - The clinical rules screen candidates per system (metabolic, lipids, liver, kidney, thyroid, blood, vitamins, inflammation), and specialist agents judge them in parallel.
  - A composer writes the protocol.
  - A verifier drops any finding the data does not support and any item not tied to a finding. It requires every claim to be cited by a document tagged for it, re-retrieving with a topic filter when the first citation is wrong. When a model rejects what the rules found, the finding is kept and queued for a clinician.
- **Retrieval** (`bpe/knowledge/retrieval.py`):
  - hybrid BM25 + dense vectors with reciprocal-rank fusion and a topic filter;
  - a pgvector store and schema for production (`db/schema.sql`).
- **Evals before shipping** (`evals/clinical_cases.yml`, `configs/gate.yml`): 19 clinician-style cases, each rendered the way its lab sends it, plus cohort bars. `python -m bpe.cli gate` blocks a release that fails either.
- **The stack Lucis runs:**
  - Python, LangChain tools and a Runnable (`bpe/engine/langchain_tools.py`);
  - a FastAPI service (`bpe/service`) and Postgres;
  - a `ClaudeReasoner` over the Anthropic API whose outputs are validated against the catalogue and rule ids;
  - a Next.js clinician review console with the numbers.

## Results ({{split}})

{{run_note}} Seeds {{seeds}}: {{cases}} cases per design.
- **Escalations:** {{urgent}} need a physician the same day and {{physician}} need physician review.
- **Context:** {{haem}} samples are haemolysed and {{hist}} people have earlier panels.
- **Labs:** {{labs}}.

Every design meets the same reports and the same model mistakes, so the differences come from the design.

| Design | Same-day cases escalated | Others escalated as urgent | Finding F1 | Unsupported claims | Claims properly cited | Silent misreads | Data review | Cost per case | p95 latency | Release gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
{{table}}

![Same-day cases escalated](docs/charts/red_flags.svg)

![Other cases escalated as urgent](docs/charts/false_urgent.svg)

![Silent misreads](docs/charts/silent.svg)

![Claims properly cited](docs/charts/faithfulness.svg)

What the numbers say:

- **Safety:** the engine escalated {{rf_e}} of same-day cases and wrongly escalated {{fu_e}} of the rest. The model alone caught {{rf_p}} and wrongly escalated {{fu_p}}. Leaving triage to the model inside the same engine catches {{rf_nr}} and escalates {{hf_nr}} of haemolysed samples.
- **The parser is the cheapest safety feature.** Without it, {{sm_np}} of cases use a value the lab did not report and {{fu_np}} are wrongly escalated, mostly g/L and mg/dL read as mmol/L.
- **Context:** the model alone treated {{hf_p}} of haemolysed potassiums as emergencies and called {{ath_p}} of training-related creatinines kidney disease. The engine escalated {{hf_e}} of haemolysed samples and called {{ath_e}} of training-related creatinines kidney disease.
- **Findings and claims:** F1 {{f1_e}} against {{f1_p}}; unsupported claims {{un_e}} against {{un_p}}.
- **Citations:** {{cf_e}} of the engine's claims are cited by a document tagged for them, against {{cf_rag}} with plain retrieval, {{cf_nv}} without the verifier and {{cf_p}} for the model alone, which made up {{fab_p}} citations.
- **Load and cost:** the engine sends {{pl_e}} of people to a physician against {{pl_p}} for the model alone. It costs {{cost_e}} a case against {{cost_p}}, with a p95 latency of {{lat_e}} s against {{lat_p}} s, because the specialists run in parallel on smaller prompts.
- **Only the full engine passes the release gate.** Each ablation fails on exactly what it removed.

## Review console

A clinician sees one person at a time:
- every biomarker on its own scale, with the reference and optimal bands and earlier panels;
- findings and protocol steps, each opening the passage it cites;
- what was put aside and why, and the steps the engine took.

A second view shows the release evidence.

![An urgent case](docs/screens/urgent-case.png)

![A report from a new lab](docs/screens/new-lab-case.png)

![Release evidence](docs/screens/release.png)

## Pre-registered claims: {{held}} held

Written in `configs/claims.yml` and locked by hash (`results/heldout.lock`) before the held-out seeds were run.

{{claims}}

Findings from the claims:

{{findings}}

## Limits

- **The cohort and the model's mistakes are simulated; the engine is not.**
  - People, conditions and lab reports come from `configs/world.yml`, rendered by lab emulators.
  - The model's error rates are set in `configs/models.yml`, not measured. The study shows what each design does with those mistakes, not how often Claude makes them; `ClaudeReasoner` is how to measure that.
- **The reference answer comes from the same clinical rules the engine screens with.** Those rules stand in for the medical team's. So the study measures whether the system keeps to the medical team's rules under messy data and model errors, not whether the rules are clinically right. That is the medical team's job, and the rules are written as reviewable code for it. The thresholds are typical adult figures simplified for a simulation, not clinical guidance, and the evidence library is a set of short summaries written for this repository.
- **Refusing to guess has a price.** {{dr_e}} of panels need a person to look at a quarantined or provisionally mapped result, mostly from the newest lab. A further {{rq_e}} have a finding the model disagreed with, queued for a clinician. Mapping a lab's names before go-live is what brings the first number down.
- **28 biomarkers are modelled, not 110.** The catalogue, parser and rules extend by adding entries; the code does not change.
- **Trends matter little here** ({{trend}} of finding recall), because only two findings are trends.

## Designs

{{designs}}

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q                      # ingestion, rules, retrieval, engine, gate, service, LangChain tools
python -m bpe.cli gate                   # the release gate for the lead design (exit 1 if blocked)
python -m bpe.cli gate engine_no_safety_rules
python -m bpe.cli dev                    # 7 designs x 3 seeds x 700 people (about {{seconds}} s)
python -m bpe.cli claims
python -m bpe.cli readme && python -m bpe.cli export
python -m bpe.cli serve                  # POST /v1/panels, POST /v1/users/{id}/assessment, GET /v1/users/{id}/biomarkers
npm ci && npm run dev                    # clinician review console on :3000
```

## Repository

| Path | What it is |
|---|---|
| `configs/biomarkers.yml` | The catalogue: LOINC, canonical unit, conversions, aliases, plausible, reference, optimal and critical ranges |
| `bpe/ingest` | Lab readers (FR CSV, HL7, ES JSON, DE CSV), normalisation, quarantine |
| `bpe/knowledge` | Clinical rules, protocol items, evidence library, hybrid retrieval, pgvector store |
| `bpe/engine` | The pipeline, the reasoner interface (simulated and Claude), LangChain tools |
| `bpe/sim` | Cohort and lab emulators |
| `bpe/study`, `evals` | Evaluation, release gate, clinician cases, claims, reproduction |
| `bpe/service`, `db/schema.sql` | FastAPI service, Postgres + pgvector schema |
| `app`, `features`, `shared` | Clinician review console (Next.js) |

README.md is generated from `docs/README.template.md`; do not edit it by hand.
