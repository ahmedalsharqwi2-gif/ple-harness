# PLE dev set: effort did not buy score, and the agent's own "all checks pass" carried no signal

**Repo:** https://github.com/ahmedalsharqwi2-gif/ple-harness · **Commit:** `efb02bb5e171bf7f155b2c7a7b1c5526da6e24ff` (`main`; the tree this text is committed on top of, with `submission.yaml`, `serve.py`, `harness.py`, `sanitize_proxy.py`, the Apache-2.0 `LICENSE` and the unpacked `artifacts/`) · **Target `model_api`:** `google-cloud/claude-opus-5-5` (declared in `submission.yaml` on `main`, which is what the evaluator runs) · **License:** Apache-2.0, as shipped in the template

**On the model:** `submission.yaml` declares `google-cloud/claude-opus-5-5`, one of the official models the competition allows, and the 29-task `artifacts/` committed here are that model's own run (its manifest names it). Our four-task dev run used `openai-compatible/DeepSeek-V4.1-Flash` through Token Lab, because no billed Vertex proxy was available to this entry; the competition allows any model for local runs. Every number is labelled with the model that produced it.

> **What the numbers are.** Two runs, both real. The 29-task analysis comes from the run shipped in the official template (commit `6ab05b9`, `claude-opus-5-5`, Pi 1.1.0), audited task by task. The four-task table and the cost figure are our own harness's run; run ids are given with them. Nothing below is a projection.

## What the kit says about these artifacts

`kit artifacts` on this commit exits 0: the server would accept the artifacts with warnings allowed. It reports 28 of 29 dev tasks usable and one empty, and it prints two warnings, quoted here exactly as the kit prints them:

> made with another version of the dev set: run the dev set again with the competition repository's current eval/dev_set.yaml

> the harness changed after these artifacts were made (changed since the run: .github/workflows/dev-subset.yml, .github/workflows/kit-check-local.yml, .github/workflows/kit-check.yml, WRITEUP.md, docs/fig-architecture.png and 7 more): the reproduction run checks whether this harness gets similar scores

The second warning is not only about `harness.py`. The provenance digest covers every tracked file except `artifacts/`, so it names the workflows, the figures and this writeup as well: any commit made after the run triggers it.

The one empty task is `foundation-strategy`. Its artifacts hold no file under `files/`, and that task's grader reads nothing else, so nothing in that folder can be graded. That is why the count is 28 of 29 and not 29 of 29.

## Headline

On the 29 public dev tasks the run scored 0.491 on average: 2 perfect, 14 below 0.5, and 4 of those at exactly zero. Three findings survived checking.

**Effort did not predict score.** The four zero-score runs used 22 to 160 agent steps; the two perfect runs used 39 and 69. The three longest runs in the whole set (160, 151, 137 steps) scored 0.0, 0.383 and 0.349.

**We could not test the agent's own verification claims.** We wanted to compare runs whose final message discloses a self-built checker against runs that do not, but the disclosure is not a stable category: hand-classifying the 29 final messages gave different counts and different means under different reasonable readings, so we report no result there rather than a number we cannot reproduce.

**Every 0.0 has a mechanical cause, and none of them is "the model was not smart enough".** Two runs produced a complete, self-validated IFC4 model and scored zero; one stopped inside a tool call; one never wrote a deliverable at all.

![Failure breakdown across the 29 dev tasks](docs/fig-failure-breakdown.png)

## Engineering finding: OpenAI-compatible clients break against Gemini in two specific places

While checking our own entry end to end we hit two failures that had nothing to do with engineering reasoning and everything to do with how an OpenAI-shaped client talks to Gemini. Both are reproducible, both were fixed in the harness, and both are the kind of thing a score curve will never show you. They sit on the OpenAI-compatible path our local dev runs use; the declared target, Claude, is called through its native API instead.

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

**The fix** is 188 lines of stdlib in `sanitize_proxy.py` (verified: `wc -l` on `main` = 188): a local proxy inside the serve container that strips the refused fields and keeps the signatures, re-attaching each one to the assistant tool call it belongs to. It adapts rather than hard-coding one field list: on a 400 naming an unknown field, it removes that field and retries.

**Measured result** after the fix, from the kit's own output on a GitHub Actions runner:
```
[PASS] build: bundle 139 MiB, built in 29 s
[PASS] model: gemini-3.1-flash-lite (openai-compatible) answered in 0.7 s through the egress proxy
[PASS] listen: websocket accepted 1 s after start
[PASS] smoke: hello.txt written, done in 2 s with 1 request(s), 3000 in / 24 out tokens
[PASS] mcp: mcp.txt written, done in 5 s with 8 request(s), 15112 in / 283 out tokens
```

Run: `github.com/ahmedalsharqwi2-gif/ple-harness/actions/runs/52859542618`. The first failing run, for contrast, is `.../runs/52858340673`.

**What this cost.** One evening of a six-day budget and no dev-set score: the dev set came from a harness that never hit this path. This is reliability work, not score work.

**What we ran, and what we did not.** The `dev-subset` workflow runs `eval/run.py` on four dev tasks, one task per job, on the same harness, on `openai-compatible/DeepSeek-V4.1-Flash` served by Token Lab, with DeepSeek-V4.1-Flash also grading the rubric task. The job log shows the gated dataset coming down (`Fetching 3360 files: 100%`) and each task's verifier image building. Each task gets its own job, one attempt (`--attempts 1`) and a 3.5-hour agent budget (`AGENT_BUDGET_SEC`): the competition allows six hours per attempt and three attempts, and our CI job's ceiling is five hours. Per task, from `kit/runs/<run>/results.json`:

| task | reward | seconds | input tokens | output tokens |
| --- | --- | --- | --- | --- |
| foundation-strategy | 0.30625 | 6545 | 41,194,591 | 156,667 |
| backfeed-energization-reply | 0.163934 | 415 | 2,543,781 | 13,106 |
| data-center-site-model | 0.000 | 10412 | 32,914,905 | 258,923 |
| seismic-diaphragm-shear | 0.000 | 6877 | 22,899,662 | 103,071 |

`foundation-strategy`, which wrote nothing at all in the template's run, produced a deliverable the kit accepted and scored 0.306. Effort still did not buy score: 41.2M input tokens bought 0.306 while 2.5M bought 0.164, and the most expensive run in the set, 32.9M tokens over 2h54m, scored exactly zero. `seismic-diaphragm-shear`, which the template's Claude run scored 0.316, scored 0.000 here on 22.9M tokens: the harness wrote a deliverable and the grader refused it.

Runs: `.../actions/runs/53007125186` (backfeed and data-center), `.../runs/53048548438` (foundation-strategy) and `.../runs/53094641335` (seismic). The first of the three measured nothing usable: four tasks in one job, two finished, then the five-hour ceiling cut it off mid-task.

## 1. Insight and failure analysis (25)

The four zeros, by cause:

1. `data-hall-mep-routing` (0.0, 124 steps) and `data-hall-mep-routing-offset` (0.0, 160 steps) both wrote a self-contained `ifcopenshell` script, both ran their own clash and express-rule validation, both reported "0 issues, 0 clashes", and both said in their final message that the grader itself was unavailable. The offset variant also produced a reconciliation file. Zero credit for either.
2. `solar-witness-test-package` (0.0, 22 steps) ends its final message with "Now the case tracking in OpenProject. Let me check API access." The run stopped mid-tool-call and delivered nothing.
3. `foundation-strategy` (0.0, 73 steps) wrote no file at all; its final message is the literal string "[tool call]". `kit artifacts` refuses it: "nothing this task's grader reads".

**The idea that failed.** Our working hypothesis was that disclosing a self-built verifier marks the runs that fail. We could not put a number on it (the disclosure is not a stable category across readings), so it stays a hypothesis. What the two IFC4 zeros do show is narrower: when the deliverable is a machine-checked binary format, an agent's reimplementation of the acceptance rules can pass while the artifact fails, and the agent has no way to tell. On table-and-formula tasks the same habit was harmless, because the checker the agent wrote was the same arithmetic the grader runs.

**Ablations: PENDING.** No controlled A/B exists yet. The first one planned re-derives each deliverable from the source documents on the four zero tasks and four mid-range tasks, everything else held fixed. Until it runs, the paragraph above is a reading of four cases, not a measured effect.

One artifact is missing from the template's folder and we did not fake it: `foundation-strategy` has no files there, so `kit artifacts` reports 28 of 29 tasks usable. Hand-editing `artifacts/` would break the manifest hashes; it had to come from a re-run, and our own run is that re-run.

## 2. Engineering reasoning (25)

`seismic-diaphragm-shear` (0.316, 94 steps) is the most instructive trajectory. The run produced a full package, design record, plan drawing, calculation workbook, an 84-row constraint register, design basis, and its code reasoning was sound: intermediate precast shear walls from UFC 3-301-01 Table 3-1 row A.6, R = 4, LRFD throughout, installed cost $340,195 against a $395,000 cap. A licensed engineer would recognise the right clause family and the right cost discipline there.

It parted from an engineer's workflow at the review step. In its own final message the run states that one erection-stage case outside the stated list fails the 4.0 in deflection limit, and that "since there's no verifier here, everything is checked against my own model, not the grader's". It found a real failure, disclosed it, and shipped the package with the failing case still inside it. An engineer preparing a stamped submittal would resolve that case or exclude it explicitly in the design basis. The run did neither, and the 0.316 is that gap.

`roof-deck-design` (0.286) shows the same shape: four required files, three zones, two gages, demand/capacity of 0.93 or less and $233,642 installed, all against its own in-plane model, not the grader's. The skills that separated passes from failures here were not CAD or solver skills; the run could draw and calculate. They were the discipline of checking a deliverable against an authority other than the one that produced it, and of noticing when no such authority exists.

## 3. Cross-model generalizability (15)

Two families now have numbers on the same four dev tasks. Claude Opus 5.5 is the declared target, and its 29-task run is the `artifacts/` committed here. DeepSeek-V4.1-Flash ran the same harness on four of those tasks.

| task | Claude Opus 5.5 | DeepSeek-V4.1-Flash |
| --- | --- | --- |
| backfeed-energization-reply | 1.000 | 0.164 |
| data-center-site-model | 1.000 | 0.000 |
| foundation-strategy | 0.000 | 0.306 |
| seismic-diaphragm-shear | 0.316 | 0.000 |
| mean, all 29 dev tasks | 0.491 | not run |

**The order flips task by task, and the model is not the only variable.** Claude wins where a machine the agent cannot see checks the deliverable; DeepSeek wins the rubric-judged one. The Claude run used the competition defaults (six hours per attempt, three attempts) and ours used one attempt and a 3.5-hour budget, so part of the two zeros is budget rather than model. Which of our harness changes help every model is not something we can claim without the ablation in section 1. The public comparison set is thin, one participant repository (`aeiwz/ple-harness`) with a `gemini-3.8-flash` run on a single dev task.

## 4. Efficiency and scaling (20)

The template's artifacts record steps but not tokens, wall-clock or API cost, so for that run the only axis is steps, and it is flat to negative: the three longest runs (160, 151, 137 steps) scored 0.0, 0.383 and 0.349.

![Score versus cost per dev task](docs/fig-score-vs-cost.png)

**Now measured.** Our run records tokens and wall-clock per task: 2.5M input tokens and 7 minutes bought 0.164, 22.9M and 1h55m bought 0.000, 32.9M and 2h54m bought 0.000, and 41.2M and 1h49m bought 0.306. More than 95% of every input count is cache reuse. Cost did not track score: the cheapest task scored second, the most expensive one scored zero.

## 5. Clarity and visuals (15)

The headline is at the top, and the failed hypothesis is stated as a failed hypothesis. The three required figures are in the repository and linked above: the failure breakdown, the score-versus-cost plot, and the harness architecture drawn from the actual call path (`serve.py` → `taskbridge.run(harness.solve)` → per-task `harness.py` → Pi with `THINKING=max` → `task-tools.ts` → relay → WebSocket → evaluator → task container). The full 29-task table is in `artifacts/manifest.json`, which keeps this under 2,000 words.

![Harness architecture](docs/fig-architecture.png)
