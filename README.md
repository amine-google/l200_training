# TripBuddy — Concierge Travel & Itinerary Agent

**Track:** Concierge Agents  
**Framework:** Google Agent Development Kit (ADK-Python)

> **Synthetic Demo Notice:** TripBuddy is a 100% synthetic educational project using local mock destination/hotel data. It contains no internal, production, or customer data and no hardcoded credentials.

---

## Problem & Solution

**Problem:** Planning a multi-day trip requires juggling destination research, seasonal weather, itemized budget checks, personal preferences, and high-stakes hotel reservations—often across disconnected tabs and without guardrails against overspending or accidental bookings.

**Solution:** **TripBuddy** is a multi-agent Concierge Travel & Itinerary Assistant built with **Google ADK**. It coordinates specialized agents in a structured pipeline, remembers traveler preferences asynchronously across sessions, scrubs PII before logging or persisting memories, routes tasks strategically between Gemini Flash and Pro models, and pauses for **Human-in-the-Loop (HITL)** approval before committing high-stakes bookings.

---

## Architecture

```mermaid
flowchart TD
    U[Traveler Request] --> G[SafetyAndPolicyPlugin<br/>Prompt-Injection & Self-Eval]
    G --> O[ObservabilityPlugin<br/>Structured JSON Logs + OTel Spans + Intent/Outcome]
    O --> C[tripbuddy_coordinator<br/>gemini-2.5-pro]
    C --> P[trip_planning_pipeline<br/>SequentialAgent]
    P --> R[destination_researcher<br/>gemini-2.5-flash]
    R --> I[itinerary_planner<br/>gemini-2.5-pro]
    I --> B[booking_executor<br/>gemini-2.5-flash]
    B -->|Cost >= $250| HITL[Human-in-the-Loop<br/>tool_context.request_confirmation]
    C -.->|after_agent_callback| AM[AsyncMemoryConsolidator<br/>asyncio.create_task]
    AM --> PII[PIIRedactor<br/>Cloud DLP + Regex]
    PII --> DB[(SQLite / DatabaseSessionService)]
```

---

## AgentOps Rubric Coverage (95 / 95)

| Category | Criteria | Implementation Evidence |
| --- | --- | --- |
| **1. Tool & Interface Design** | Comprehensive Tool Docstrings | Detailed Google-style docstrings (purpose, args, returns, recovery hints) on every tool in [`src/tripbuddy/tools/travel_tools.py`](src/tripbuddy/tools/travel_tools.py) |
| | Descriptive Naming | Specific action names: `search_destination_highlights`, `estimate_trip_budget`, `check_seasonal_weather_advisory`, `reserve_hotel_booking_with_confirmation`, `retrieve_traveler_preferences` |
| | Explicit JSON Schemas | Strict Pydantic v2 `BaseModel` input/output schemas (`extra="forbid"`, numeric & literal bounds) in [`src/tripbuddy/tools/schemas.py`](src/tripbuddy/tools/schemas.py) |
| | Guided Error Handling | `GuidedToolError` returns structured `error_code`, `recovery_instructions`, and `valid_options` so the LLM self-corrects without crashing |
| **2. Context & Memory** | Robust System Instructions | Clear agent constitution & specialist prompts in [`src/tripbuddy/prompts.py`](src/tripbuddy/prompts.py) |
| | History Compaction | ADK `EventsCompactionConfig` + token-aware sliding-window summarizer in [`src/tripbuddy/memory/compaction.py`](src/tripbuddy/memory/compaction.py) |
| | Persistent Session State | ADK `DatabaseSessionService` + SQLite persistent memory store in [`src/tripbuddy/memory/store.py`](src/tripbuddy/memory/store.py) |
| | Async Memory Operations | Non-blocking `asyncio.create_task` background extraction & consolidation in [`src/tripbuddy/memory/async_consolidator.py`](src/tripbuddy/memory/async_consolidator.py) |
| **3. Orchestration & Logic** | Multi-Agent Patterns | ADK `LlmAgent` Coordinator + `SequentialAgent` pipeline (`destination_researcher` → `itinerary_planner` → `booking_executor`) in [`src/tripbuddy/agent.py`](src/tripbuddy/agent.py) |
| | Strategic Model Routing | `ModelRouter` in [`src/tripbuddy/routing.py`](src/tripbuddy/routing.py) routes fast lookup/formatting to `gemini-2.5-flash` and complex planning/orchestration to `gemini-2.5-pro` |
| | Guardrails & Policy Plugins | ADK `BasePlugin` (`SafetyAndPolicyPlugin`) + `SelfEvalGuardrail` in [`src/tripbuddy/plugins/guardrails.py`](src/tripbuddy/plugins/guardrails.py) |
| | Human-in-the-Loop Hooks | ADK `tool_context.request_confirmation(...)` gate for reservations >= `$250` in `reserve_hotel_booking_with_confirmation` |
| **4. Observability & Tracing** | Structured JSON Logging | `structlog` JSON renderer with Cloud-Logging-compatible fields in [`src/tripbuddy/observability/logging.py`](src/tripbuddy/observability/logging.py) |
| | Intent vs. Outcome Capture | `ObservabilityPlugin` logs `tool_intent` before execution and `tool_outcome` + latency after execution in [`src/tripbuddy/observability/intent_tracker.py`](src/tripbuddy/observability/intent_tracker.py) |
| | Distributed Tracing | OpenTelemetry `TracerProvider` (Cloud Trace / OTLP / Console) with trace/span IDs injected into logs in [`src/tripbuddy/observability/tracing.py`](src/tripbuddy/observability/tracing.py) |
| | PII Redaction | `PIIRedactor` (Google Cloud DLP + deterministic regex fallback) scrubbing both logs and memory persistence in [`src/tripbuddy/observability/pii.py`](src/tripbuddy/observability/pii.py) |
| **5. Infrastructure & CI/CD** | Automated Evaluation Suites | Golden dataset in [`evals/golden_dataset.evalset.json`](evals/golden_dataset.evalset.json), regression suite in [`tests/test_eval_regression.py`](tests/test_eval_regression.py), and GitHub Actions CI in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| | Infrastructure as Code | Terraform config in [`infra/terraform/`](infra/terraform/main.tf), [`Dockerfile`](Dockerfile), and ADK CLI deploy script in [`scripts/deploy.sh`](scripts/deploy.sh) |
| | Secure Secret Management | Zero hardcoded keys; Google Cloud Secret Manager provider with env fallback in [`src/tripbuddy/security/secrets.py`](src/tripbuddy/security/secrets.py) |

---

## Quickstart

### 1. Local Setup & Verification

```bash
cp .env.example .env
# Add your Gemini API key to .env (or configure Vertex AI)

uv sync --extra dev
uv run pytest -v
```

### 2. Run Interactively with Google ADK

```bash
# Launch the ADK Web UI
uv run adk web src

# Or run a single turn from the CLI
uv run python -m tripbuddy.runner "Plan a 3-night moderate food and culture trip to Lisbon in spring."
```

### 3. Deploy to Google Cloud

```bash
# Provision GCP APIs, Artifact Registry, IAM, Secret Manager, and Cloud Run
terraform -chdir=infra/terraform init
terraform -chdir=infra/terraform apply -var="project_id=YOUR_GCP_PROJECT_ID"

# Or deploy directly with Google ADK CLI
GOOGLE_CLOUD_PROJECT=YOUR_GCP_PROJECT_ID ./scripts/deploy.sh cloud_run
```
