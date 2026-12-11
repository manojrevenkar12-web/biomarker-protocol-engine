# 0001: Parse and quarantine before any reasoning

## Context
Partner labs send the same biomarker in different units, number formats and names. French labs report glucose and lipids in g/L with decimal commas, Spanish labs in mg/dL, the HL7 feed uses detection-limit qualifiers, and a new German lab names tests the catalogue does not know. A model reading the raw report is usually right, but when it is wrong it is silently wrong: a g/L glucose read as mmol/L looks like a hypoglycaemia.

## Decision
Every report goes through a deterministic parser before the model sees anything. One canonical unit per biomarker, conversions in the catalogue, case-aware units (G/L is not g/L), plausibility ranges. Anything that cannot be trusted is quarantined with a reason. A model may propose what an unknown name means; the catalogue accepts it only if the unit and value fit, and the case goes to data review.

## Consequences
In the dev study, removing the parser lets 16% of cases use a value the lab did not report and wrongly escalates 6.2%. The price is a data-review queue (18% of panels in the simulated cohort, mostly from the newest lab), which falls as a lab's names are mapped before go-live.
