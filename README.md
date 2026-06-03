# StudyAssistant

A personal study management desktop application built during graduate entrance exam preparation. Combines adaptive review scheduling, AI-assisted tutoring, structured question banks, and peer-to-peer note sharing in a single Tkinter application.

## Motivation

Standard spaced-repetition tools (Anki, SuperMemo) are designed for indefinite, general-purpose learning. They assume all knowledge points are equally important, that there is no deadline, and that subjects do not differ in priority. None of these assumptions hold during exam preparation:

- A deadline exists, and the strategy should tighten as it approaches.
- Subjects have different weights, and individual knowledge points have different importance.
- Overdue items piling onto a single day produces a "review hell" that defeats the purpose.

StudyAssistant addresses these by keeping the half-life memory model from spaced repetition, but adding an exam-aware scheduler on top.

## Features

- **Adaptive review scheduling** — half-life memory model with self-tuning parameters, multi-factor priority, and exam-phase-dependent strategy.
- **10-day rolling plan** — distributes load across a sliding window, prevents single-day overload, and avoids future task starvation.
- **AI-assisted tutoring** — integrates OpenAI-compatible chat models (Gemini via OpenAI compatibility, GPT-4-family, etc.) for one-on-one explanations, gap analysis, and incremental problem solving.
- **Structured question bank** — JSON schema for problems with subject, school, concept, and style tags; AI-driven concept relation graph for organizing knowledge points.
- **Peer note sharing** — two users on Tailscale can exchange knowledge points and attached Word notes over XML-RPC.
- **Word note management** — every knowledge point is backed by a local `.docx` file, automatically created and openable from the app.

## Screenshots

### Knowledge Point Input
![Input](docs/screenshots/screenshot-01-input.png)

### Knowledge Library with AI Suite
![Library](docs/screenshots/screenshot-02-library.png)

### Question Bank with Concept Relation Graph
![Question Bank](docs/screenshots/screenshot-03-question-bank.png)

### Adaptive 10-Day Rolling Review Plan
![Plan](docs/screenshots/screenshot-04-plan.png)

### Peer Note Sharing over Tailscale
![Peer Network](docs/screenshots/screenshot-05-peer-network.png)

## Tech Stack

Python 3 · Tkinter (UI) · SQLite (storage) · python-docx (note files) · OpenAI-compatible HTTP client (AI engine abstraction) · XML-RPC (peer service) · Tailscale (transport) · PyInstaller (packaging).

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│                      Tkinter UI Layer                    │
│   Input · Review · Library · Question Bank · Plan · Peer │
└─────────┬──────────────────────────────────────┬─────────┘
          │                                      │
          ▼                                      ▼
┌──────────────────┐                  ┌───────────────────┐
│ Scheduler        │                  │ AI Engine         │
│  half-life model │                  │  prompt templates │
│  priority score  │                  │  model abstraction│
└─────────┬────────┘                             │
          │                                      │
          ▼                                      ▼
┌──────────────────────────────────────────────────────────┐
│                  SQLite + Word Note Store                │
│   knowledge · question_bank · review_history · friends   │
└──────────────────────────────────────────────────────────┘
          ▲                                      ▲
          │                                      │
          └────────────┐            ┌────────────┘
                       ▼            ▼
                  ┌────────────────────┐
                  │  P2P Service       │
                  │  XML-RPC server    │
                  │  Tailscale virtual │
                  │  LAN transport     │
                  └────────────────────┘
```

## Adaptive Review Algorithm

The scheduler is the core of the application. It is documented in detail here because it represents the bulk of the design work.

**Memory model.** Each knowledge point has an estimated half-life `H` (in days). Retrievability at time `t` after the last review is

```
R(t) = 2^(-t / H)
```

When the user grades a review on a 1–6 scale, the score is mapped to an expected recall probability:

| Score | Recall |
|-------|--------|
| 1–2   | 0.15   |
| 3     | 0.60   |
| 4     | 0.80   |
| 5     | 0.90   |
| 6     | 0.97   |

The prediction error (actual − predicted recall) feeds back to update `H`: under-prediction lengthens `H`, over-prediction shortens it. This forms a self-tuning closed loop.

**Priority score.** Each due item is ranked by

```
score = 70 · expected_loss
      + 24 · exam_value
      + 22 · urgency
      + 28 · weakness
      + phase_weight · exam_pressure
```

where `expected_loss = 1 - R(t)`, `exam_value` blends subject weight (60%) and item importance (40%), `weakness` aggregates low mastery, error rate, and re-learning flags, and `exam_pressure` is bounded by remaining days until the exam.

**Exam-phase weighting.** The strategy switches based on days remaining:

| Phase       | Window     | Strategy emphasis                              |
|-------------|------------|------------------------------------------------|
| normal      | > 90 days  | forgetting-curve faithfulness                  |
| strengthen  | 30–90 days | mastery and importance                         |
| sprint      | 7–30 days  | exam value                                     |
| final       | ≤ 7 days   | high-value, low-mastery, error-prone items     |

**10-day rolling balance.** Rather than pinning every overdue item to today, the scheduler considers a 10-day window. A `movable()` predicate decides whether a candidate item can be safely deferred to a later day in the window. It checks:

- post-deferral retrievability `R(t + Δ)` stays above a safety floor,
- low-mastery items cannot be deferred far,
- high-importance items cannot be deferred far,
- re-learning-flagged items cannot be deferred,
- the marginal forgetting loss from deferral is bounded.

This separates *already-incurred* forgetting (caused by being overdue, cannot be recovered by piling onto today) from *additional* forgetting (caused by further deferral, which is what the predicate actually bounds). Spreading catch-up across several days within a controlled risk envelope is the explicit goal.

**Anti-starvation.** If the latter days of the rolling window are empty, low-risk items from overloaded earlier days are moved forward (subject to the same `movable()` check), so the user always sees a continuous forward plan.

## Peer Note Sharing

Two users join the same Tailscale virtual LAN (which provides WireGuard encryption and bypasses NAT). Each side runs an XML-RPC server exposing:

- `get_friend_list()` — returns the peer's knowledge-point list.
- `download_item(k_id)` — returns one knowledge point plus its Word notes as binary blobs.

The client side sends standard XML-RPC calls over HTTP on the Tailscale interface (`100.x.x.x:8888`). Files are transferred as `xmlrpc.client.Binary` payloads and reconstructed locally.

### Limitations

This is a deliberately minimal P2P design for trusted small groups, not a production-grade sharing system:

- Tailscale provides transport-layer encryption (WireGuard); the application layer has no authentication. Anyone on the same tailnet who knows the listening port can read all shared items.
- No access control, audit log, or rate limiting.
- XML-RPC is a legacy protocol; a modern build would use gRPC or REST with proper auth.

These are acceptable trade-offs for a personal study tool used among classmates, but are stated explicitly so users understand the boundary.

## Setup

```bash
git clone https://github.com/gooku362/study-assistant.git
cd study-assistant
pip install -r requirements.txt
python -m study_assistant
```

The first launch creates a local `data/` directory containing an empty SQLite database. Configure an OpenAI-compatible API endpoint in **AI Settings** to enable AI features. The application also runs without AI configured; non-AI features continue to work, and AI actions will prompt for an API key.

### Packaging

A single-file executable can be built with PyInstaller:

```bash
pyinstaller --onefile --windowed -n StudyAssistant study_assistant/__main__.py
```

## Privacy Notice

- Do **not** commit your local `data/` directory. It contains your personal study notes.
- Do **not** commit your API keys. The default `config.json` template ships with an empty `api_key` field.
- Do **not** redistribute real exam problems through the question bank without authorization. The public version ships with no real problems.

## AI Assistance Disclosure

This project was personally designed and iteratively developed with AI coding assistance (Codex). The system architecture, the review scheduling algorithm, the peer-sharing design, and the iteration direction are the author's own work. AI tools were used for GUI implementation, boilerplate code, and routine refactoring. The author has reviewed and understands all included code.

## Development Timeline

This repository is a cleaned public release of a project developed iteratively during exam preparation. The early prototypes were not tracked with Git, so the public commit history begins at the cleaned release. The local build milestones below reflect the actual development progression:

| Date       | Milestone                                               |
|------------|---------------------------------------------------------|
| 2026-05-10 | Initial Tkinter + SQLite prototype; balanced review     |
| 2026-05-11 | Adaptive scheduling, backlog recovery, review history   |
| 2026-05-13 | Selectable review queue, recovery scheduling            |
| 2026-05-14 | Question bank, concept relation graph, soft planner     |
| 2026-05-16 | Splash screen, icon, PyInstaller packaging              |
| 2026-05-20 | 10-day rolling schedule, UI cleanup                     |
| 2026-06    | English public release, code cleanup, documentation     |

## License

MIT — see [LICENSE](LICENSE).

## Author

[@gooku362](https://github.com/gooku362)
