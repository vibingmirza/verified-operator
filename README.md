# Verified Operator

An autonomous, vision-driven computer-use agent that doesn't just act on a
screen — it **verifies each action actually worked** and produces a full
audit trail proving it.

Most computer-use agents show you nothing when they finish: no proof of
what happened, no way to tell whether a click silently missed, no record
you could hand to a compliance team. This one does the opposite: every
action is checked against a stated expectation, and every run produces a
human-readable report.

## Architecture

```
┌─────────────┐      screenshot       ┌──────────────────┐
│   Sandbox    │ <───────────────────  │     Operator      │
│  (Docker,    │                       │  (agent loop):    │
│  virtual     │ ──────────────────>   │  Claude computer- │
│  desktop +   │      action            │  use tool decides │
│  Chromium)   │                       │  next step         │
└─────────────┘                       └────────┬──────────┘
                                                │
                                        before/after screenshots
                                                │
                                                v
                                       ┌──────────────────┐
                                       │    Verifier       │
                                       │  separate Claude   │
                                       │  call: did the     │
                                       │  expected change   │
                                       │  actually happen?  │
                                       └────────┬──────────┘
                                                │
                                                v
                                       ┌──────────────────┐
                                       │   Audit Trail     │
                                       │  logs + report.html│
                                       └──────────────────┘
```

**sandbox/** — Dockerized virtual desktop (Xvfb + fluxbox + Chromium),
streamed via noVNC, with a small FastAPI action server (`action_server.py`)
exposing `/screenshot` and `/action` so the outside world can see and
control it.

**agent/** — The orchestrator. `agent_loop.py` runs the loop: Claude (with
the computer-use tool) picks an action, it's executed in the sandbox,
`verifier.py` independently checks whether the stated expectation was met,
and `audit.py` logs everything.

**dashboard/** — A minimal web UI: type a task, watch it happen live via
an embedded noVNC view, get a link to the audit report when done.

**tests/benchmark.py** — Runs a batch of tasks and reports real success
rate + step-verification rate, so claims about reliability are backed by
numbers, not vibes.

## Setup

This runs on either provider:

- **Gemini (free, no card needed)** — the default. Get a key at https://aistudio.google.com/apikey
- **Claude computer-use (paid, more capable)** — get a key at https://console.anthropic.com, and set `OPERATOR_PROVIDER=anthropic`

1. Install Docker and Docker Compose (or use a browser-based option like GitHub Codespaces).
2. Set your key:
   ```bash
   export GEMINI_API_KEY=your-key-here
   ```
3. Build and run everything:
   ```bash
   docker compose up --build
   ```
4. Open the dashboard: http://localhost:7000 (or the forwarded port URL if using Codespaces)

## Running a single task from the CLI

```bash
cd agent
python3 agent_loop.py "Search for 'weather in Lahore' and report the top result" "https://www.google.com"
```

This prints the outcome and a path to `report.html` with the full
step-by-step audit trail (including every screenshot and verification
verdict).

## Running the benchmark

```bash
cd tests
python3 benchmark.py tasks.json
```

Outputs a success rate and a step-verification rate across all tasks in
`tasks.json`, plus a JSON file with full per-task results. Edit
`tasks.json` to add your own tasks.

## Why this is the differentiator

The industry hit a real reliability wall in 2026 — state-of-the-art
computer-use agents dropped from ~85% to ~20% success on harder,
more realistic benchmarks. Nobody has solved general reliability yet.
This project doesn't claim to either — instead it makes failure
*visible and provable* rather than silent, which is what actually
unlocks trust in regulated, high-stakes workflows (forms, claims,
data entry) where "it probably worked" isn't good enough.

## Status / next steps

- [ ] Run the benchmark against a real target workflow and record numbers here
- [ ] Add retry/self-correction when verification fails mid-task
- [ ] Add human-in-the-loop approval step for high-risk actions (e.g. final submit)
- [ ] Package as a one-click deploy (Fly.io / Render) for public demo link
