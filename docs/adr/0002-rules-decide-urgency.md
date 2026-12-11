# 0002: Rules decide urgency; models judge findings

## Context
A missed same-day value is the worst outcome for a preventive-health service, and a false alarm sends a healthy person to an emergency room. A model asked "is this urgent?" is good but not perfect, and it does not reliably read context: haemolysis raises potassium, heavy training raises creatinine and CK.

## Decision
Same-day escalation is decided by rules (`critical`), with context checks for haemolysis and muscle damage, and two safety nets: a result with no unit escalates if any plausible reading is critical, and an unmapped test escalates if it is far outside the lab's own range. The model never lowers an escalation. Findings below that bar are proposed by rule screening per clinical system and judged by specialist agents; a rejection is kept for a clinician.

## Consequences
The engine escalates every same-day case in the dev study. Leaving triage to the model inside the same engine misses 8.9% and escalates 17% of haemolysed samples. The rules stand in for the medical team's and must be reviewed by them; the code is written to be reviewed.
