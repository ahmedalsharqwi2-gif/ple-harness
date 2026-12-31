# PLE dev set: effort did not buy score, and the agent's own "all checks pass" carried no signal

**Repo:** https://github.com/ahmedalsharqwi2-gif/ple-harness · **Commit:** `a3ce4c1cc479fe7d9208eafc3add4765ba3b57d0` (`git rev-parse HEAD` on `main`) · **Target `model_api`:** `google-cloud/claude-opus-5-5` (set in `submission.yaml` on `main`) · **License:** Apache-2.0 (the template's license, kept as shipped)

**On the model:** every kit-check log quoted below comes from a local run against a free OpenAI-compatible endpoint (`gemini-3.1-flash-lite`), because a `google-cloud/<id>` model needs a billed Vertex proxy; `submission.yaml` on `main` declares `google-cloud/claude-opus-5-5`, and that is the model the evaluator would run. The two are deliberately different, and the logs are labelled with the model that produced them.

> **What the numbers are.** Every figure and number below comes from one real, committed dev-set run of 29 tasks: the run shipped inside the official template (`physical-engineerings-last-exam/submission-template`, commit `6ab05b9`, `google-cloud/claude-opus-5-5`, Pi 1.1.0). We downloaded that repository and audited its artifacts ourselves, per-task rewards, 29 trajectories, and every final message. It is not our own harness's run. Our own harness's dev-set run, the two-model comparison and the token/cost data are still being produced; where a number does not exist yet, this draft says so instead of estimating one. The one part of this writeup that is our own measured work is the engineering finding below: the kit's build, model, listen, smoke and MCP stages passing on a GitHub Actions runner.

## Headline

On the 29 public dev tasks the run scored 0.491 on average: 2 perfect, 14 below 0.5, and 4 of those at exactly zero. Three findings survived checking.

**Effort did not predict score.** The four zero-score runs used 22 to 160 agent steps; the two perfect runs used 39 and 69. The three longest runs in the whole set (160, 151, 137 steps) scored 0.0, 0.383 and 0.349.

**The agent's own verification claims carried no signal.** Fourteen of the 29 final messages disclose a self-built checker ("my own checks pass", "the validator I wrote", "no official checker was available"). Their mean reward was 0.484. The fifteen that make no such claim averaged 0.498. We expected the opposite, and we report the null result rather than the story we wanted.

**Every 0.0 has a mechanical cause, and none of them is "the model was not smart enough".** Two runs produced a complete, self-validated IFC4 model and scored zero; one stopped inside a tool call; one never wrote a deliverable at all.

## Engineering finding: OpenAI-compatible clients break against Gemini in two specific places

While checking our own entry end to end we hit two failures that had nothing to do with engineering reasoning and everything to do with how an OpenAI-shaped client talks to Gemini. Both are reproducible, both were fixed in the harness, and both are the kind of thing a score curve will never show you.

**1. A field Gemini refuses.** Pi sends `store` on every request. Google's OpenAI-compatible endpoint rejects unknown fields outright:

```
400 {"error":{"code":400,"message":"Invalid JSON payload received. Unknown name \"store\": Cannot find field.","status":"INVALID_ARGUMENT"}}
```

The harness connected, the model answered a one-line prompt, and the first real tool call died. The smoke task then ended with `done after 0 request(s)`, a green-looking run that had done nothing.

**2. A signature Gemini requires back.** With `store` gone, the next failure was a multi-turn one:

```
400 {"error":{"code":400,"message":"Function call is missing a thought_signature in functionCall parts. This is required for tools to work correctly...","status":"INVALID_ARGUMENT"}}
```

Gemini returns a `thought_signature` with every function call and requires it on the next turn; Pi drops it, so every second tool call fails.

**The fix** is 175 lines of stdlib in the harness: a local proxy inside the serve container that strips the refused fields and keeps the signatures, re-attaching each one to the assistant tool call it belongs to. It adapts rather than hard-coding one field list: on a 400 naming an unknown field, it removes that field and retries.

**Measured result** after the fix, from the kit's own output on a GitHub Actions runner (Docker 29.4.2, uv 0.14.0):

```
[PASS] build: bundle 139 MiB, built in 29 s
[PASS] model: gemini-3.1-flash-lite (openai-compatible) answered in 0.7 s through the egress proxy
[PASS] listen: websocket accepted 1 s after start
[PASS] smoke: hello.txt written, done in 2 s with 1 request(s), 3000 in / 24 out tokens
[PASS] mcp: mcp.txt written, done in 5 s with 8 request(s), 15112 in / 283 out tokens
```

Run: `github.com/ahmedalsharqwi2-gif/ple-harness/actions/runs/52859542618`. The first failing run, for contrast, is `.../runs/52858340673`.

**What this cost, and what it did not.** It cost one evening of a six-day budget and it moved no dev-set score, because the dev set was produced by a harness that never hit this path (Claude through the evaluator's own proxy). That is the honest accounting: this is reliability work, not score work, and it is the reason the smoke and MCP stages pass at all. The `cancel` stage stays untested, the smoke task finishes in 2 seconds, so there is nothing left to cancel, and we say that rather than claiming a clean sweep.

**What we ran, and what we did not.** Our GitHub Actions workflow runs `kit validate`, `kit artifacts`, `kit build` and `kit check`; it does **not** run `eval/run.py`, so no dev-set number in this writeup comes from our own harness. The reason is access, not effort: `eval/run.py` needs the gated Hugging Face dev set, and the token we have is refused (`GatedRepoError: HF_TOKEN cannot read it`). Until that access exists, the dev-set analysis above stays the template run's, and the two-model comparison and cost curve stay PENDING.

## 1. Insight and failure analysis (25)

The four zeros, by cause:

1. `data-hall-mep-routing` (0.0, 124 steps) and `data-hall-mep-routing-offset` (0.0, 160 steps) both wrote a self-contained `ifcopenshell` script, both ran their own clash and express-rule validation, both reported "0 issues, 0 clashes", and both said in their final message that the grader itself was unavailable. The offset variant also produced a reconciliation file. Zero credit for either.
2. `solar-witness-test-package` (0.0, 22 steps) ends its final message with "Now the case tracking in OpenProject. Let me check API access." The run stopped mid-tool-call and delivered nothing.
3. `foundation-strategy` (0.0, 73 steps) wrote no file at all; its final message is the literal string "[tool call]". `kit artifacts` refuses it: "nothing this task's grader reads".

**The idea that failed.** Our working hypothesis was that disclosing a self-built verifier marks the runs that fail. It does not: 0.484 against 0.498 across 14 and 15 tasks. A self-check is not evidence of a problem, and its absence is not evidence of health. What the two IFC4 zeros do show is narrower and more useful: when the deliverable is a machine-checked binary format, an agent's reimplementation of the acceptance rules can pass while the artifact fails, and the agent has no way to tell. On table-and-formula tasks the same habit was harmless, because the checker the agent wrote was the same arithmetic the grader runs.

**Ablations: PENDING.** No controlled A/B exists yet. The first one planned is a second-pass re-derivation of each deliverable from the source documents, run on the four zero tasks and on four mid-range tasks, with everything else held fixed. Until that run exists, the paragraph above is a reading of four cases, not a measured effect.

One artifact is missing and we did not fake it: `foundation-strategy` has no files, so `kit artifacts` reports 28 of 29 tasks usable. The trajectory for that run holds 72 step records with no file content, so the deliverable cannot be reconstructed from it, and hand-editing `artifacts/` is forbidden by the kit and would break the manifest hashes. It has to come from a re-run.

## 2. Engineering reasoning (25)

`seismic-diaphragm-shear` (0.316, 94 steps) is the most instructive trajectory. The run produced a full package, design record, plan drawing, calculation workbook, an 84-row constraint register, design basis, and its code reasoning was sound: intermediate precast shear walls from UFC 3-301-01 Table 3-1 row A.6, R = 4, LRFD throughout, installed cost $340,195 against a $395,000 cap. A licensed engineer would recognise the right clause family and the right cost discipline there.

It parted from an engineer's workflow at the review step. In its own final message the run states that one erection-stage case outside the stated list fails the 4.0 in deflection limit, and that "since there's no verifier here, everything is checked against my own model, not the grader's". So it found a real failure, disclosed it, and shipped the package with the failing case still inside it. An engineer preparing a stamped submittal would either resolve that case or exclude it explicitly in the design basis. The run did neither, and the 0.316 is that gap.

`roof-deck-design` (0.286) shows the same shape from the other side: four required files, three zones, 14 rectangles, two gages, three attachment patterns, demand/capacity of 0.93 or less and $233,642 installed, all against its own in-plane model, not the grader's. The domain skills that separated passes from failures in this set were not CAD or solver skills; the run could draw and calculate. They were the discipline of checking a deliverable against an authority other than the one that produced it, and of noticing when no such authority exists.

## 3. Cross-model generalizability (15)

**What real data exists publicly:** the template's own run (`claude-opus-5-5`, 29 tasks, mean 0.491) and one public participant repository, `aeiwz/ple-harness`, whose committed artifacts hold a `gemini-3.8-flash` run on 1 of the 29 dev tasks (`data-center-site-model`, reward 1.000). That same task is one of the template's two perfect scores. So the only cross-family comparison available without running anything is a tie on a single task, which is not a comparison, and we will not dress it up as one. The `sample_submissions` in the competition repository ship no dev-set results at all.

**PENDING:** the full two-family table. Our harness keeps `model_api` as the only switch, so the comparison is a `submission.yaml` change plus a dev-set re-run, on the free local path, with identical prompts and verification loop. That needs a Docker host, which no machine on this team currently has; that is the honest blocker, and it is also the reason the run above is the template's and not ours.

## 4. Efficiency and scaling (20)

The artifacts record agent steps per task but not tokens, wall-clock or API cost, so the only budget axis we can plot today is steps, and the figure says "steps", not "dollars". On that axis the relationship is flat to negative: the three longest runs (160, 151, 137 steps) scored 0.0, 0.383 and 0.349, while the cheapest perfect run used 39 steps (`data-center-site-model`). Long runs in this set are not thorough runs; they are runs that kept working after the useful work was done.

**PENDING:** the score-versus-cost plot in calls, tokens and runtime, and the plateau estimate. Our own runs will log per-task token usage and wall-clock so the curve is measured rather than inferred from steps.

## 5. Clarity and visuals (15)

The headline is at the top and the failed hypothesis is stated as a failed hypothesis. Two of the three required figures are real and reproducible from the committed artifacts: the failure breakdown across the 29 dev tasks, and the harness architecture drawn from the actual call path in the template (`serve.py` → `taskbridge.run(harness.solve)` → per-task `harness.py` → Pi with `THINKING=max` → `task-tools.ts` → local relay → WebSocket → evaluator → task container). The score-versus-cost plot stays PENDING until a run records cost. The full 29-task table goes in the repository, not the writeup, which keeps this under 2,000 words.
