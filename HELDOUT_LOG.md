# Held-out log

| Date | Lock | Result |
|---|---|---|
| 2026-12-11 | claims `e26de6081451de8c`, dev `a6ea7d30768301af` | Seeds 73, 74, 75 run once: 10 of 11 claims held. `confounders_are_read_in_context` failed. |

## The failed claim

The claim said the engine never escalates a haemolysed sample as urgent. On the held-out seeds it escalated 1 of 95 haemolysed, non-urgent cases (1.0%): case 75-180, an HL7 report.

The potassium was read correctly as haemolysed and not escalated. The same report also carried an ALT result with its unit missing, a piece of lab mess the emulator adds at random. The missing-unit safety net (ADR 0002) escalated it, because one plausible reading of that ALT was critical. The escalation was the safety net working as designed. The claim was worded too broadly: it counted any urgent decision on a haemolysed sample, not only one caused by the potassium.

Nothing was changed after the run: the claim, the safety net and the metric stand as locked. Two fixes are possible for the next study, each to be pre-registered before any new held-out run:
- measure what the claim meant, an urgent decision caused by a haemolysed potassium;
- or ask the lab for the unit before escalating a missing-unit result that is critical under only one reading.

The second trades a small false-alarm rate for a delay on a possibly critical value, which is a decision for the medical team.

Everything else held. Red-flag recall was 100% against 94.4% for the model alone, and 2.9 per 1,000 other cases were wrongly escalated. 100% of the engine's shown claims were cited by a document tagged for them.
