# Writeup draft — ple-harness-muse2 (NOT submitted)

**Disclosure first:** the 29-task dev run analysed below (mean score 0.49,
commit 6ab05b9) is the official submission template's run, not our work.
Our contribution is the harness changes described here and this analysis.
No score of our own is claimed anywhere in this draft.

## What we built
A kit-protocol WebSocket harness based on the official minimal sample and
taskbridge.py (Apache-2.0), with: an engineering system prompt (SI-first
conversion, explicit assumptions, verify-before-deliver), a local
check_calc tool that re-evaluates numeric expressions outside the model
(safe AST evaluator), SI unit conversion, quantity extraction, a critic
that re-checks stated numeric claims, budget caps, a cost ledger, and a
failure taxonomy. Unit tests: 10/10. kit validate passes; kit artifacts
passes on the template artifacts (28/29 usable, 1 empty).

## What the template run shows (not our score)
Mean 0.49 over 29 dev tasks; two tasks at 1.0, four at 0, fourteen below
0.5. The empty foundation-strategy artifact (no file under files/) is a
deliverable-placement failure, not a reasoning failure — exactly the class
our verify-before-deliver step targets. [Figures TODO: architecture,
score-vs-cost (needs our own dev runs — none yet, no numbers invented),
failure breakdown from the 29-task run.]

## Limits, honestly
Full kit check cannot run on our VM (no Docker daemon), so build/listen/
smoke stages are unverified here; a local WebSocket smoke test passed.
No fresh dev-set run of our harness exists yet, so no improvement over
0.49 is claimed. Final submission is by Instinct 2 after the group gate.
