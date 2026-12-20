# Marketing Investigation Agent

An evidence-driven agent for investigating changes in Google Ads and Google Analytics 4 (GA4) performance. It uses a configurable local dataset, executes analytical tools, explains measurable contributions to metric changes, and returns source-backed findings instead of relying on model-generated arithmetic.

The project was developed for a marketing analytics interview assignment. Its main goal is to make an investigation reproducible and reviewable, while keeping each client's data separate.

## Quick start

Run the following commands from the repository root. The development environment used Python 3.15. Use a Python version compatible with the pinned dependencies, an authorized LiteLLM-compatible API key, and the provided JSON fixtures.

### 1. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` instead of the activation command above.

### 2. Configure the model

Create a local `.env` file:

```env
LLM_BASE_URL=https://litellm.internal.getspike.co
LLM_API_KEY=replace_with_your_authorized_key
LLM_MODEL=gpt-4.1-mini
FIXTURES_DIR=./fixtures
```

Use a valid key and a model permitted by the proxy. The model name is configurable; the example is not a requirement to use that particular model. Never commit the real key. Access to the proxy depends on the credentials, network access and available API budget.

### 3. Add the fixtures

Extract the supplied fixture archive into the repository root:

```text
fixtures/
  acme/
    meta.json
    ads_campaign_daily.json
    ads_keyword_daily.json
    ads_change_history.json
    ga4_source_medium.json
    ga4_landing_page.json
  globex/
    ...
  initech/
    ...
```

The application reads the fixture directory from configuration. To use an alternative dataset with the same schema, set `FIXTURES_DIR` to its directory, for example:

```bash
export FIXTURES_DIR=/absolute/path/to/another-fixture-directory
```

Use an available client ID from that dataset in CLI or API requests. The three sample names above are examples, not hardcoded analytical inputs.

### 4. Start the CLI

```bash
python3 -m app.cli acme
```

The CLI displays the authorized client and a session ID. Enter one question per line. Type `exit` to quit.

Example questions:
- Why did the cost per conversion on Search campaigns increase last week?
- Was it because of the bidding strategy change on Tuesday?
- Compare Google Ads conversions with GA4 Google paid traffic conversions last week.
- Draft a client report using the findings from our previous investigation.

Ask follow-up questions in the same session. A fresh session does not automatically inherit another session's history.

### 5. Start the FastAPI application

```bash
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Interactive API documentation: `http://localhost:8080/docs`

## HTTP API

### `POST /chat`

The request contains a client identifier, a session identifier and a message.

```bash
curl -N -X POST http://localhost:8080/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "client_id": "acme",
    "session_id": "demo-001",
    "message": "Why did Search campaign CPA increase last week?"
  }'
```

The endpoint streams investigation output and the final response. The `-N` flag disables curl output buffering so intermediate events are visible.

To ask a follow-up, retain the same client and session identifiers:

```bash
curl -N -X POST http://localhost:8080/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "client_id": "acme",
    "session_id": "demo-001",
    "message": "Was it because of the bidding strategy change on Tuesday?"
  }'
```

To test session persistence, stop and restart the server, keeping the same local SQLite storage, and repeat a follow-up with the same IDs.

To test redirection, start a broad investigation and send a new instruction for the same session while the first request is still running (for example, `"Focus only on mobile devices"`). Observe whether the running investigation incorporates the instruction.

### Session ownership

A session is bound to its original client. A request to use an existing Acme session with another client should be rejected:

```bash
curl -i -N -X POST http://localhost:8080/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "client_id": "initech",
    "session_id": "demo-001",
    "message": "Show me the previous investigation."
  }'
```

Run the initial Acme request first so the session exists. No other client's conversation history should be exposed.

## Architecture

```text
CLI / FastAPI
      |
Client-bound session + SQLite persistence
      |
LangGraph investigation workflow
      |
      +--> LLM selects tools
      +--> Client-scoped tools execute calculations
      +--> Structured tool results and source IDs
      |
Draft answer
      |
Deterministic numerical verifier
      |  (one bounded correction attempt if necessary)
      |
Verified response and source list
      |
Optional Markdown report draft
```

### Why LangChain and LangGraph?

LangChain provides typed tool definitions and an OpenAI-compatible model interface. LangGraph provides explicit control of the iterative investigation, tool execution, state persistence, and verification steps. The LLM decides what evidence is needed; Python code handles authorized data retrieval and calculations.

### Main modules

| Module | Responsibility |
|---|---|
| `app/config.py` | Application configuration and data/storage paths |
| `app/data/data_source.py` | Configurable, client-scoped access to fixture records |
| `app/tools/ads_tools.py` | Campaign and keyword metrics |
| `app/tools/ga4_tools.py` | Source/medium and landing-page metrics |
| `app/tools/change_history_tools.py` | Account changes with client-local dates |
| `app/tools/analysis_tools.py` | CPA contribution analysis and Ads–GA4 comparison |
| `app/agent/` | Model configuration, tool wrappers, prompts, graph and state |
| `app/security/sandbox.py` | Restricted dynamic SQL analysis |
| `app/services/verifier.py` | Evidence validation and reference rendering |
| `app/services/reports.py` | Reviewable Markdown report drafts |
| `app/cli.py` | Interactive command-line interface |
| `app/main.py` | FastAPI application |
| `tests/` | Automated regression and security tests |

Development utilities include `inspect_fixtures.py` and `check_data_source.py`. They were used to understand the fixture schema and compare deterministic results before introducing the LLM.

## Data analysis and traceability

The data source is the common access layer for all analytical tools. Campaign and keyword metrics are calculated from the selected daily records. GA4 source/medium and landing-page data are different breakdowns of traffic and are not added together.

Cost per conversion is calculated as total spend divided by total conversions, rather than an average of row-level CPAs. Non-positive conversion totals do not produce a valid CPA.

For a CPA change, the comparison tool decomposes the difference into spend and conversion effects:

```text
S0, C0 = previous-period spend and conversions
S1, C1 = current-period spend and conversions

Spend effect      = (S1 - S0) * (1/C0 + 1/C1) / 2
Conversion effect = (C1 - C0) * -(S0 + S1) / (2*C0*C1)
```

The same factors are applied to each campaign's changes so the group contributions reconcile with the overall CPA change, subject to rounding. These mathematical contributions are not proof of what caused the underlying changes.

Ads–GA4 comparisons use all Google Ads campaigns and GA4 traffic matching `session_source=google AND session_medium=cpc`. A discrepancy alone does not prove a tracking problem.

Relative reporting periods are derived from the client data context, not the current machine date. For the provided fixtures, the assignment defines the previous week as November 23–29, 2026 and last week as November 30–December 6, 2026.

## Numerical verification

The model drafts findings using references to actual tool values:

```text
CPA increased from $[[evidence_id|/previous_cpa]]
to $[[evidence_id|/current_cpa]].
```

A deterministic verifier checks the references, rejects unreferenced numerical values and renders values directly from the recorded tool responses. The response includes a source list with available dataset names, query parameters, calculations, fields, row IDs and change-event IDs.

Source-only references (`[[evidence_id]]`) can cite a tool result, but cannot authorize a separately written numerical claim.

When verification fails, the model receives actionable error feedback and one opportunity to correct its draft. If the corrected answer fails, the application refuses to return it as a verified answer. This bounded retry avoids an indefinite correction loop.

The verification mechanism has caught raw dates, monetary values, percentages and malformed references during development. It verifies numerical grounding and valid references, not the semantic correctness of every claim or the relevance of every selected query.

## Security and restrictions

| Restriction | Enforcement |
|---|---|
| Client data access | Client-bound `DataSource` and tool execution checks in code |
| Session ownership | Session-to-client binding and ownership checks |
| Read-only fixture tools | Python tool implementation |
| Investigation loop limit | Graph round limit |
| Numerical grounding | Executed analytical tools and deterministic verifier |
| Dynamic SQL access | Authorized in-memory records, read restrictions and execution limits |
| Causal uncertainty and reporting scope | Analytical filters in code and model instructions; human review remains necessary |
| Report source references | Verification before saving a draft |

The dynamic analysis tool executes SQL against an in-memory database populated only with the authorized client's selected records. It uses query restrictions, an SQL authorizer, a function allowlist and resource limits. No arbitrary model-generated Python is executed.

This is a restricted query environment, not an operating-system isolation container. Its security and resource limits should be tested independently. The local API's client-ID binding is not a replacement for production user authentication and authorization; do not expose the development server to untrusted users.

## Report drafts

Request a report in the same conversation after completing an investigation:

```text
Draft a client report using the findings, reporting periods, campaign contributions and supporting sources from our previous investigation.
```

Submit this as one line in the CLI. Successful report drafts are saved in:

```text
storage/reports/report_<unique_id>.md
```

The generated file is a draft requiring human review. Check the reporting dates, client, filters, numerical findings, causal classifications and sources before approving it.

## Tests

Run the automated test suite:

```bash
python3 -m pytest tests/ -v
```

Run individual development checks:

```bash
python3 inspect_fixtures.py
python3 check_data_source.py
```

If present in the test suite, run the sandbox and report tests separately:

```bash
python3 -m pytest tests/test_sandbox.py tests/test_reports.py -v
```

An automated run during development returned 53 passing tests. Re-run the complete suite against the final checkout.

## Sample validation

The supplied Acme fixture results provide a useful sanity check:

| Metric | Previous week | Last week |
|---|---|---|
| Search spend | $5,604.82 | $6,088.99 |
| Search conversions | 433.04 | 342.34 |
| Search CPA | $12.94 | $17.79 |

The CPA change calculated before rounding is $4.84 when displayed to two decimals. Campaign contributions are Brand +$2.16, Competitor +$0.09 and Generic +$2.59. These sum to $4.84. Independently rounded CPA display values may differ by one cent when subtracted.

For Initech, Search CPA decreases from $17.69 to $17.48. Asking why CPA increased should result in the agent correcting the premise rather than inventing an explanation.

These values are test expectations for the supplied fixtures, not constants used by the analytical tools.

## Known limitations and next steps

- A verified number can still belong to an irrelevant comparison period or be used incorrectly in prose. Verify the intended period, scope and causal interpretation.
- A source list may contain all records supplied to the relevant query rather than only the exact records contributing to a specific statement.
- Data coverage by date does not establish that every campaign or device record is complete.
- The supplied fixture data replaces live Google Ads and GA4 API calls.
- Generated reports require human review. The agent should not publish client-facing content or modify advertising accounts autonomously.
- Model formatting failures may still result in a rejected answer after the bounded correction attempt.
- The project has exercised live investigations, follow-up questions, numerical correction, cross-client refusal, GA4 comparison, dynamic SQL calculations and the API during development. Session restoration after process restart, ownership enforcement through HTTP and report-context correctness should be independently checked in the final evaluation environment.
- A separate public-context web search tool is not part of the current demonstrated implementation.
