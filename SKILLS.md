# SKILLS.md

## Add a biomarker
1. Add it to `configs/biomarkers.yml`: LOINC, canonical unit, every unit labs use with its conversion, aliases per language, plausible, reference, optimal and critical ranges (sex-specific where they differ).
2. Add the findings it supports to `bpe/knowledge/rules.py` with a support predicate, the protocol items in `bpe/knowledge/corpus.py`, and at least one evidence document tagged for each finding and item.
3. Add a clinician case to `evals/clinical_cases.yml`; run `python -m pytest -q` and `python -m bpe.cli gate`.

## Onboard a new partner lab
1. Write its reader in `bpe/ingest/parsers.py` and an emulator in `bpe/sim/labs.py`; test the round trip in `tests/test_ingest.py`.
2. Run its sample reports through `normalise` and read the quarantine reasons. Add the missing aliases to the catalogue before go-live; the data-review rate for that lab should fall to the rate of the others.

## Change a clinical rule or threshold
Change it in `bpe/knowledge/rules.py`, add or update the clinician case that shows why, then run `python -m bpe.cli gate` and the dev study. The release gate must still pass.

## Connect Claude
`ClaudeReasoner(api_key=...)` (or an injected `transport` for tests). Measure its real error rates on de-identified panels before trusting the simulated ones in `configs/models.yml`.

## Regenerate reports
`python -m bpe.cli dev && python -m bpe.cli claims && python -m bpe.cli readme && python -m bpe.cli export`

## Run the held-out seeds (once)
`python -m bpe.cli lock`, commit, `python -m bpe.cli heldout`, regenerate reports, write up `HELDOUT_LOG.md`, commit.

## Refresh console screenshots
`npx next build && npx next start -p 3100 &` then `CHROME=/usr/bin/google-chrome python scripts/screenshots.py http://localhost:3100`.
