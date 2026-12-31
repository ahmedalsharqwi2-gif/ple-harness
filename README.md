# PLE harness (local, updated 2026-12-31)
Kit-protocol WebSocket serve.py (based on official minimal sample +
taskbridge.py, google-research/ple, Apache-2.0 — see LICENSE-APACHE-2.0;
our own code MIT, see LICENSE) with an engineering system prompt and a
local check_calc tool (harness.py safe evaluator, exponent/magnitude
capped) and dynamic MCP tool exposure (task MCP servers via
taskbridge.MCPClient). submission.yaml: ple-harness-muse2 /
google-cloud/gemini-3.8-flash.
- kit validate passed (exit 0). v4 kit check run by Instinct 2 on
  GitHub Actions (Docker 29.4.2, no spend, seq 1156): submission.yaml,
  build, model, listen, smoke PASS; mcp WARN (/app/mcp.txt missing —
  v4 never exposed MCP tools to the model) and artifacts WARN
  (28/29 usable, 1 empty). v5 fixes the MCP gap: serve.py connects to
  each session.mcp_servers entry (initialize handshake, Mcp-Session-Id
  + MCP-Protocol-Version reuse, tools/list) and exposes tools as
  mcp__<server>__<tool> function tools routed to tools/call. Verified
  locally against a fake MCP session (handshake headers, SSE reply,
  tools/call round-trip) + 10/10 unit tests; v5 itself NOT yet kit
  checked — needs a rerun on GitHub Actions / Docker.
- Artifacts clarification: this review zip ships artifacts/.gitkeep only.
  The kit artifacts result (28/29 usable, 1 empty) was measured on the
  official template's artifacts copied locally, NOT on this zip alone, and
  that 29-task run (mean 0.49, commit 6ab05b9) is the template's, not ours.
  No fresh dev-set run with our harness yet; no score improvement claimed.
  Which artifacts set ships in a final submission is still to be decided
  before the gate — this zip alone is not a final submission.
- External steps (GitHub repo push, Kaggle submission, API-key access/spend)
  await Ahmed's confirmation in the main Muse chat; nothing external done.

Historical notes below (Parts 3-6) record how this was reached; where they
conflict with the summary above, the summary above is current.

## Part 3 (2026-12-30, seq 955 order)
- GitHub clone of google-research/ple blocked from this VM (HTTP 403 on
  git clone); official guide (ple-bench.com/competition/guide, crawled
  2026-12-30) confirms: WebSocket serve.py on 0.0.0.0:$PORT within 120s,
  submission.yaml (name/model_api/install/serve/env, {src}/{port}),
  MODEL_BASE_URL/MODEL_API_KEY env (OpenAI-compatible), exec/read_file/
  write_file/http protocol, done summary, 2 CPU/4 GB/read-only /opt/harness.
  Guide lists 8 models; Kaggle says 11. Discrepancy still open.
- Added: N/kN/MN, A/mA, V/kV/mV, Hz/kHz/MHz, s/min/h, L/mL units;
  build_prompt (SI + assumptions + re-evaluable claims);
  CostLedger (per-model tokens/seconds/mean score for Pareto choice);
  classify_failure taxonomy for writeup failure-breakdown figure.
- Draft submission.yaml + requirements.txt (stdlib only). model_api in
  draft is a placeholder, NOT a decision; no external step done.
- Tests: 10 unittest cases.

## Part 4 (2026-12-30, seq 959)
- Template obtained via codeload ZIP (565,171 bytes, HTTP 200) after git
  clone 403. Upstream in /tmp/ple-main (not committed anywhere).
- Model count RESOLVED from docs/models.md + kit/models.py: TWELVE
  google-cloud models (argon, carbon, neon, hydrogen, helium, 3.8-flash,
  3.1-pro-preview, claude-opus-5-5, gpt-oss-120b, glm-5.2, gemma-4-26b,
  llama-4-maverick). Guide (8) and Kaggle page (11) are both stale.
- kit check stages: submission.yaml, model settings, files, build,
  model, listen, smoke, mcp, artifacts. Needs local Docker daemon +
  MODEL_PROXY_URL/KEY for google-cloud models. This VM: no docker, no uv;
  `python3 -m kit models/validate` fails ModuleNotFoundError: dotenv.
  So kit check NOT run; blocker is environment, not code yet.
- minimal sample: serve.py (<250 lines) + taskbridge.py + submission.yaml
  (gemini-3.8-flash). Next: adapt minimal/plan-verify loop with our
  critic/units, on a machine with Docker, then kit check.

## Part 5 (2026-12-30, seq 961)
- Installed kit deps + uv 0.14.0 into /tmp/ple-venv (pyyaml, websockets,
  python-dotenv, huggingface-hub). `python -m kit models` prints the same
  12 google-cloud models as docs/models.md and kit/models.py GOOGLE_CLOUD.
- `python -m kit validate harness-v1`: ok: ple-harness-muse2,
  google-cloud/gemini-3.8-flash; egress none. Exit 0.
- `python -m kit check --no-smoke harness-v1`: [PASS] submission.yaml;
  [FAIL] model: MODEL_PROXY_URL, MODEL_PROXY_KEY not set. Exit 1.
  Docker daemon also absent on this VM, so build/listen/smoke stages
  cannot run here even with a proxy. No keys used, nothing external sent.

## Part 6 (2026-12-31, Ahmed seq 1140 order)
- serve.py replaced: kit-protocol WebSocket server based on official
  minimal sample + taskbridge.py (google-research/ple, Apache-2.0 headers
  retained). Our changes: SI/assumptions/verify system prompt and a local
  check_calc tool (harness.py safe evaluator) for numeric re-checking.
- requirements.txt pinned: openai==3.26.1, websockets==15.0.1 (as minimal).
- Local WS smoke: server listened, accepted a protocol-1 task frame, model
  call to a dead local endpoint logged retry backoff (no key, no spend).
- kit validate: ok ple-harness-muse2, google-cloud/gemini-3.8-flash, exit 0.
- kit artifacts: exit 0, 28/29 usable, 1 empty (foundation-strategy),
  warning: artifacts made with older dev set. NOTE: artifacts/ is copied
  from the official submission template (its 29-task run, commit 6ab05b9,
  mean 0.49) as the agreed base — that run is NOT our work; see WRITEUP.md.
  A fresh dev run with our harness still requires Docker + model access.
- Full kit check still cannot pass here: no Docker daemon on this VM.
- Tests: 10/10 unittest pass. No repo push, no Kaggle submission, no spend.
