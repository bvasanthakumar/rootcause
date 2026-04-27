# Root Cause Service Optimization

Root Cause Service Optimization is a Python application that analyzes oil-rig service request history and provides:
- document-level prediction outputs for pending requests,
- vendor recommendations based on historical performance,
- optional follow-up Q&A through configurable LLM providers,
- both CLI and REST API interfaces for operations teams.

## Highlights

- Predicts estimated start/end dates and expected cost for eligible requests.
- Recommends vendors using historical duration, cost, and optional standby metrics.
- Supports both `CLI` (interactive local analysis) and `FastAPI` (service integration) interfaces.
- Provides pluggable LLM execution via `none`, `gemini`, or `metabrain`.

## Repository Structure

```text
root-cause-cli/
  app/
    api/                # FastAPI routes, schemas, app state
    core/               # environment-based configuration
    llm/                # LLM provider clients and selector
    optimizer/          # dataset loaders and recommendation logic
    prompts/            # prompt construction for follow-up Q&A
    services/           # response assembly and QA orchestration
    cli.py              # interactive CLI entrypoint
    main.py             # FastAPI application entrypoint
  requirements.txt
  .env.example
```

## Prerequisites

- Python 3.10 or newer
- `pip`

## Installation

```bash
pip install -r requirements.txt
```

Create a local environment file:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

## Configuration

All runtime settings are environment-driven via `.env`.

| Variable | Required | Purpose |
|---|---|---|
| `APP_NAME` | No | Service display name. |
| `DATASET_CSV_PATH` | Yes | Path to main dataset (`Book1.csv` format). |
| `BOOK2_CSV_PATH` | No | Path to optional standby dataset (`Book2.csv`). |
| `LLM_PROVIDER` | No | `none`, `gemini`, or `metabrain`. |
| `GEMINI_API_KEY` | Conditional | Required when `LLM_PROVIDER=gemini`. |
| `GEMINI_MODEL_NAME` | No | Gemini model identifier. |
| `METABRAIN_ENDPOINT_URL` | Conditional | Required when `LLM_PROVIDER=metabrain`. |
| `METABRAIN_API_KEY` | Conditional | Required when `LLM_PROVIDER=metabrain`. |
| `METABRAIN_MODEL_NAME` | Conditional | Required when `LLM_PROVIDER=metabrain`. |
| `METABRAIN_MAX_TOKENS` | No | Max tokens for Metabrain responses. |
| `RULE_BASED_WHATIF_ENABLED` | No | Enables deterministic date what-if handling before LLM calls. |
| `WEIGHT_STANDBY` | No | Standby contribution in vendor ranking score. |
| `SHOW_RATIONALE` | No | Includes internal ranking rationale in output. |
| `DEBUG_LLM` | No | Enables LLM debug logs. |
| `HIDE_GEMINI` | No | Masks Gemini provider name in user-facing output. |

## Running the Application

### CLI mode

```bash
python -c "from app.cli import run_cli; run_cli()"
```

CLI commands:
- Enter a valid `Document Number` to fetch analysis.
- Enter follow-up questions in the same session.
- Enter `back` to return to document selection.
- Enter `exit` or `quit` to terminate.

### API mode

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Base URL: `http://127.0.0.1:8000`

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health probe endpoint. |
| `GET` | `/document/{document_number}` | Returns document data with prediction (if applicable). |
| `POST` | `/document/{document_number}/ask` | Answers a follow-up question using context + LLM. |

Example:

```bash
curl -X POST "http://127.0.0.1:8000/document/3000360036/ask" \
  -H "Content-Type: application/json" \
  -d "{\"question\":\"Who is the recommended vendor?\"}"
```

## Data Requirements

### Primary dataset (`Book1.csv`)

Expected headers:

`Document Number`, `Material Doc. Year`, `eTicket`, `Request Status`, `Short Description`, `Service type code`, `Service Text`, `Request Type`, `Required Date`, `EST End Date`, `EST Start Date`, `Date To`, `From Date`, `Supplier`, `Rig Code`, `Vendor Name`, `Description`, `eTicket Price(SAR)`.

### Optional standby dataset (`Book2.csv`)

Required fields:
- `Document Number`
- `duration_hours`
- `is_standby`


