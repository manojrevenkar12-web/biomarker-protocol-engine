# 0003: Verify and cite every claim

## Context
A protocol a member will act on must not contain findings the data does not support or advice with no source. Retrieval helps a model cite, but a model still attaches plausible-looking citations to the wrong document.

## Decision
After the specialists and the composer, a verifier checks each finding against its support predicate, drops protocol items with no finding behind them, and checks that each citation's document is tagged for the claim. A wrong citation is re-retrieved with a topic filter; a claim with no source is held back.

## Consequences
In the dev study, 100% of the engine's shown claims are cited by a document tagged for them, against 69% with plain retrieval and 70% without the verifier. The verifier costs no model calls.
