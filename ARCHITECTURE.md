# AutoQA — Architecture Document

## 1. Project Overview

AutoQA is an AI-powered test case generation system that takes software requirement documents as input and produces structured, validated test cases through a multi-agent pipeline. It also generates Playwright browser automation scripts targeting the OrangeHRM demo application, executes them, and produces HTML/Excel reports.

**Tech Stack:**
- Python 3.11
- OpenAI-compatible LLM via OpenRouter (`https://openrouter.ai/api/v1`, model: `gpt-4o-mini`)
- Streamlit 1.39 (UI)
- Pydantic 2.9 (data validation)
- Playwright 1.48 + pytest-playwright (browser automation)
- openpyxl / xlsxwriter / pandas (export)
- Plotly (charts)
- Jinja2 (HTML report templates)
- Loguru (structured logging)

---

## 2. Directory Structure

```
AutoQA/
├── app.py                          # Entry point — launches Streamlit UI
├── config.py                       # Loads .env, exposes singleton `settings`
├── conftest.py                     # Pytest fixtures (orangehrm_login, browser_context_args)
├── pytest.ini                      # Pytest configuration and markers
├── debug_coverage.py               # Standalone script to trace coverage calculation
├── requirements.txt                # Python dependencies
├── .env                            # Environment variables (API keys, Playwright config)
├── .gitignore                      # Git ignore rules
├── cleanup.sh                      # Shell script — removes generated_scripts/ and __pycache__
├── __init__.py                     # Root package init — re-exports TestCase, TestSuite
├── ReadMe.md                       # Project README
│
├── agents/                         # Multi-agent LLM pipeline
│   ├── __init__.py                 # Exports all agent classes
│   ├── requirement_parser.py       # Agent 1 — parses raw text → structured requirements
│   ├── risk_analyzer.py            # Agent 2 — scores risk/priority per requirement
│   ├── scenario_generator.py       # Agent 3 — generates test scenarios from requirements
│   ├── test_case_generator.py      # Agent 4 — generates detailed test cases from scenarios
│   ├── validation_agent.py         # Agent 5 — deduplicates, validates, calculates coverage
│   └── playwright_script_generator.py  # Agent 6 — generates Playwright Python scripts
│
├── analytics/
│   ├── __init__.py                 # Exports CoverageMatrixGenerator
│   └── coverage_matrix_generator.py  # Builds coverage matrix + traceability matrix
│
├── executor/
│   ├── __init__.py                 # Exports PlaywrightRunner, TestConfig, ReportGenerator
│   ├── test_config.py              # OrangeHRM test environment config
│   ├── playwright_runner.py        # Runs generated scripts via subprocess + pytest
│   └── report_generator.py         # Generates styled HTML execution reports
│
├── frontend/
│   ├── __init__.py                 # Exports main function
│   └── streamlit_ui.py             # Streamlit app — 4 tabs (Input, Analytics, Export, Execute)
│
├── integrations/
│   ├── __init__.py                 # Exports JiraClient
│   └── jira_client.py              # JIRA REST API client (fetch tickets, push test cases)
│
├── models/                         # Pydantic schemas
│   ├── __init__.py                 # Re-exports all model classes
│   ├── requirement_schema.py       # Requirement, RequirementAnalysis, RequirementSet
│   ├── test_case_schema.py         # TestCase, TestSuite
│   └── coverage_schema.py          # RequirementCoverage, CoverageMatrix, TraceabilityMatrix
│
├── utils/
│   ├── __init__.py                 # Exports legacy functions + setup_logger
│   ├── openai_helper.py            # Creates OpenAI client (supports custom base_url)
│   ├── exporter.py                 # JSON/CSV/Excel export for test cases and reports
│   └── logger.py                   # Loguru configuration (console + rotating file)
│
├── samples/                        # Sample requirement documents (.txt)
│   ├── sample_requirement.txt      # User authentication system
│   ├── ecommerce_checkout.txt      # E-commerce checkout flow
│   ├── user_permissions.txt        # Role-based access control
│   ├── api_integration.txt
│   ├── complex_integration.txt
│   ├── file_upload.txt
│   ├── minimal_edgecase.txt
│   ├── expose_payment_flaws.txt
│   └── sample_hrm.txt
│
├── generated_scripts/              # Output — LLM-generated Playwright test files
└── test_results/
    ├── screenshots/                # Playwright screenshots per test case
    └── reports/                    # HTML + JSON pytest reports
```

---

## 3. Configuration

### 3.1 `config.py` — Settings Singleton

On import, `config.py`:
1. Calls `load_dotenv()` to read `.env`.
2. Instantiates a `Settings` object that reads:
   - `OPENAI_API_KEY` (required) — validated to start with `sk-` or `sk-proj-`.
   - `OPENAI_BASE_URL` (required) — set to `https://openrouter.ai/api/v1`.
   - `MODEL_NAME` (optional, default `gpt-4o-mini`).
   - `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` (all optional).
3. Exports a module-level `settings` singleton used by every agent.

Note: `Settings` also defines a `get_openai_init_params()` method returning `{"api_key": ...}`, but this method is never called anywhere — all agents use `create_openai_client()` from `utils/openai_helper.py` directly.

### 3.2 `.env` Variables

| Variable | Purpose | Default |
|---|---|---|
| `OPENAI_API_KEY` | LLM API key (OpenRouter) | — (required) |
| `OPENAI_BASE_URL` | LLM endpoint | — (required, no default in code; set to `https://openrouter.ai/api/v1` in .env) |
| `MODEL_NAME` | LLM model | `gpt-4o-mini` |
| `JIRA_BASE_URL` | JIRA instance URL | — |
| `JIRA_EMAIL` | JIRA auth email | — |
| `JIRA_API_TOKEN` | JIRA auth token | — |
| `TEST_BASE_URL` | Playwright target URL | OrangeHRM demo login |
| `TEST_USERNAME` | OrangeHRM username | `Admin` |
| `TEST_PASSWORD` | OrangeHRM password | `admin123` |
| `PLAYWRIGHT_HEADLESS` | Headless browser mode | `true` |
| `PLAYWRIGHT_TIMEOUT` | Page timeout (ms) | `30000` |
| `PLAYWRIGHT_SLOW_MO` | Slow motion delay (ms) | `0` |

---

## 4. Data Models (Pydantic Schemas)

### 4.1 `models/requirement_schema.py`

| Model | Fields | Purpose |
|---|---|---|
| `Requirement` | requirement_id, title, description, category, risk_level, priority (p0–p3), impact, complexity, dependencies, acceptance_criteria, business_value (1–10), frequency_of_use, security_sensitive | Single requirement with risk metadata |
| `RequirementAnalysis` | requirement (Requirement), risk_score (0–100), risk_factors, recommended_test_count, estimated_effort_hours | Risk analysis output per requirement |
| `RequirementSet` | requirements, total_count, high/medium/low_risk_count, critical_priority_count | Collection wrapper |

Enums: `RiskLevel`, `Priority`, `ImpactLevel`, `ComplexityLevel` — defined but fields use plain strings for flexibility with LLM output.

### 4.2 `models/test_case_schema.py`

| Model | Fields | Purpose |
|---|---|---|
| `TestCase` | test_id, requirement_id, test_type, priority, preconditions, test_steps (list), expected_result, acceptance_criteria, coverage_reference | Single test case |
| `TestSuite` | test_cases (list), coverage_percentage (0–100), total_requirements, covered_requirements | Collection with coverage metrics |

### 4.3 `models/coverage_schema.py`

| Model | Fields | Purpose |
|---|---|---|
| `RequirementCoverage` | requirement_id, requirement_title, mapped_test_cases, coverage_percentage, status (full/partial/none), gaps, test_count | Per-requirement coverage |
| `CoverageMatrix` | total/covered/partially_covered/uncovered requirements, overall_coverage, requirement_coverage_list, untested/over_tested lists, high_risk metrics | Full coverage report |
| `TraceabilityMapping` | test_case_id, test_case_name, mapped_requirements, test_type, priority, risk_level, execution_status, pass_fail | Single test↔requirement link |
| `TraceabilityMatrix` | mappings, requirements_to_tests (dict), tests_to_requirements (dict), orphaned_tests, orphaned_requirements | Bi-directional traceability |

---

## 5. Agent Pipeline — Detailed Flow

The core pipeline is a 5-step sequential chain, each step feeding its output to the next. An optional 6th step generates executable Playwright scripts.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        USER INPUT                                       │
│  (Paste text / Upload .txt, .md, .pdf, .docx)                          │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │ raw requirement text (str)
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  STEP 1: RequirementParser                                               │
│  ─────────────────────────                                               │
│  • Sends requirement text to LLM with a structured extraction prompt     │
│  • LLM returns JSON with: requirement_id, title,                         │
│    functional_requirements[], non_functional_requirements[],              │
│    acceptance_criteria[], edge_cases[], dependencies[]                    │
│  • Cleans markdown code blocks from LLM response                         │
│  • Extracts JSON via regex, validates structure                          │
│  • Fallback: heuristic line-by-line parsing if LLM fails                 │
│  • Fallback: generates requirement_id from MD5 hash of text              │
│                                                                          │
│  Output: Dict[str, Any] (parsed_requirements)                            │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  STEP 2: RiskAnalyzer                                                    │
│  ────────────────────                                                    │
│  • Iterates over ALL requirements (functional + non-functional +         │
│    edge_cases) as a flat list                                            │
│  • For each requirement, sends to LLM asking for:                        │
│    risk_level, priority (p0–p3), impact, complexity, risk_score (0–100), │
│    risk_factors[], recommended_test_count, estimated_effort_hours,        │
│    security_sensitive, frequency_of_use                                  │
│  • Creates Requirement + RequirementAnalysis Pydantic objects             │
│  • Assigns sequential IDs: REQ_001, REQ_002, ... across all categories   │
│  • Fallback: keyword-based heuristic scoring                             │
│    (e.g., "payment"/"security" → high risk, "display"/"ui" → low risk)   │
│                                                                          │
│  Output: List[RequirementAnalysis]                                       │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  STEP 3: ScenarioGenerator                                               │
│  ─────────────────────────                                               │
│  • Receives parsed_requirements dict                                     │
│  • Builds requirement list with IDs (REQ_001, REQ_002, ...) matching     │
│    the same sequential order as RiskAnalyzer                             │
│  • Sends to LLM requesting 5–10 scenarios covering:                      │
│    happy path, error handling, edge cases, security, performance         │
│  • Each scenario has: scenario_id (SC_001...), scenario_name,            │
│    description, test_type, priority, covered_requirements[]              │
│  • Validates covered_requirements are in REQ_XXX format and within range │
│  • Fallback: creates scenarios from requirements directly                │
│    (1 per functional req + 1 negative + edge cases + performance)        │
│                                                                          │
│  Output: List[Dict[str, Any]] (scenarios)                                │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  STEP 4: TestCaseGenerator                                               │
│  ─────────────────────────                                               │
│  • Iterates over each scenario, sends to LLM individually                │
│  • LLM returns per scenario: preconditions, test_steps[],                │
│    expected_result, acceptance_criteria                                   │
│  • Creates TestCase Pydantic objects with:                               │
│    - test_id: TC_001, TC_002, ...                                        │
│    - requirement_id: extracted from scenario's covered_requirements       │
│    - coverage_reference: scenario_id (SC_XXX)                            │
│  • Validates test_steps has ≥ 2 steps                                    │
│  • Fallback: generates template steps based on test_type                 │
│    (functional/negative/edge_case/performance each have different         │
│     step templates)                                                      │
│                                                                          │
│  Output: List[TestCase]                                                  │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  STEP 5: ValidationAgent                                                 │
│  ───────────────────────                                                 │
│  • Deduplication: creates signature from (test_type + normalized steps   │
│    + normalized expected_result), removes duplicates                     │
│  • Schema validation: runs Pydantic model_validate on each TestCase,     │
│    checks test_steps is non-empty, warns on short expected_result        │
│  • Coverage calculation (with parsed_requirements):                      │
│    - total = len(functional + non_functional + edge_cases)               │
│    - covered = count of unique requirement_ids across test cases          │
│    - percentage = (covered / total) × 100, capped at 100%               │
│  • Coverage calculation (without parsed_requirements):                   │
│    - 100% if any test cases exist                                        │
│  • Returns TestSuite with validated test cases + coverage metrics         │
│                                                                          │
│  Output: TestSuite                                                       │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  STEP 5b: CoverageMatrixGenerator (analytics)                            │
│  ────────────────────────────────────────────                            │
│  • Runs sequentially AFTER ValidationAgent (same UI step 5/5)            │
│  • Builds requirement_id → [test_case_ids] mapping                       │
│  • For each RequirementAnalysis:                                         │
│    - If 0 tests → status "none"                                          │
│    - If tests ≥ recommended_test_count → status "full" (100%)            │
│    - Otherwise → status "partial" (tests/recommended × 100%)             │
│  • Identifies gaps: missing test count, missing negative tests for       │
│    high-risk requirements, missing edge case tests                       │
│  • Calculates high-risk-specific coverage                                │
│  • Generates TraceabilityMatrix: bi-directional mapping of               │
│    test_case_id ↔ requirement_id, identifies orphaned items              │
│                                                                          │
│  Output: CoverageMatrix + TraceabilityMatrix                             │
└──────────────────────────────────────────────────────────────────────────┘
```

### Requirement ID Assignment Strategy

All agents use the same sequential numbering across the flattened list:
```
functional_requirements[0]     → REQ_001
functional_requirements[1]     → REQ_002
...
non_functional_requirements[0] → REQ_{len(func)+1}
...
edge_cases[0]                  → REQ_{len(func)+len(non_func)+1}
```

This ensures consistent IDs across RiskAnalyzer, ScenarioGenerator, TestCaseGenerator, and CoverageMatrixGenerator.

---

## 6. LLM Interaction Pattern

Every agent that calls the LLM follows the same pattern:

1. **Build prompt** — structured prompt with explicit JSON schema, instructions to return "JSON only, no markdown".
2. **Call OpenAI API** — via `utils/openai_helper.create_openai_client()` which supports custom `base_url` for OpenRouter. Temperature varies by agent: 0.2 (RequirementParser, PlaywrightScriptGenerator), 0.3 (RiskAnalyzer, TestCaseGenerator), 0.4 (ScenarioGenerator).
3. **Clean response** — strip markdown code blocks (`\`\`\`json ... \`\`\``), whitespace.
4. **Extract JSON** — regex search for `{...}` or `[...]` in the cleaned text.
5. **Parse and validate** — `json.loads()`, then normalize fields with defaults.
6. **Fallback** — if any step fails, use heuristic/template-based generation.

Max tokens per call: 1000 (RiskAnalyzer), 1500 (TestCaseGenerator), 2000 (RequirementParser, PlaywrightScriptGenerator), 3000 (ScenarioGenerator).

---

## 7. Playwright Test Execution Pipeline

### 7.1 Script Generation (Agent 6: PlaywrightScriptGenerator)

- Takes each `TestCase` and sends to LLM with a detailed prompt containing:
  - OrangeHRM module selectors (Admin, PIM, Leave, Time, Recruitment)
  - Common element selectors (buttons, inputs, tables, toasts)
  - Required code structure using the `orangehrm_login` fixture
  - Instructions to avoid brittle assertions (no hardcoded names, no exact counts)
- **Validation** (`_is_runnable_script`):
  - Blocks unsupported Playwright patterns (async, `to_have_count_greater_than`, etc.)
  - Blocks brittle patterns (`"John Doe"`, `"Jane Smith"`, `to_have_count(0)`)
  - Blocks malformed expect calls
  - Runs `ast.parse()` to verify Python syntax
  - Normalizes known-invalid selectors (bare `nav` → `nav[aria-label="Sidepanel"]`)
- **Template fallback**: generates a working script with module navigation based on keyword matching in test steps, screenshot capture, and TODO comments.
- Output: Python files saved to `generated_scripts/test_tc_XXX.py`.

### 7.2 Pytest Fixtures (`conftest.py`)

- `orangehrm_login` (function-scoped): navigates to OrangeHRM login page, fills credentials, clicks submit, waits for dashboard URL, yields authenticated `Page` object.
- `browser_context_args` (session-scoped): sets viewport to 1920×1080, ignores HTTPS errors.

### 7.3 Test Execution (`executor/playwright_runner.py`)

- Builds a `subprocess` command: `sys.executable -m pytest <scripts> -v --tb=short --html=<report> --self-contained-html --json-report --json-report-file=<path> --browser=chromium [--headed]`.
- Parses results from the JSON report file (`test_results/reports/results.json`).
- Fallback: parses stdout for PASSED/FAILED/ERROR/SKIPPED counts.
- Returns structured dict: `{total, passed, failed, skipped, duration, tests[]}`.

### 7.4 Report Generation (`executor/report_generator.py`)

- Uses Jinja2 to render a self-contained HTML report with:
  - Summary metrics (total, passed, failed, skipped)
  - Animated pass-rate progress bar
  - Per-test styled cards with error messages
  - Styled with gradient backgrounds and hover effects

Note: the default `test_suite_name` parameter in `generate_report()` is `"Salesforce Test Suite"` (a leftover from earlier development), but the Streamlit UI always passes `"OrangeHRM Test Suite"` explicitly.

---

## 8. Streamlit UI — 4 Tabs

### Tab 1: Input & Generate

1. **Input methods**: paste text or upload file (.txt, .md, .pdf, .docx).
   - PDF: parsed via `PyPDF2.PdfReader`.
   - DOCX: parsed via `python-docx`, joining paragraph text.
   - Others: decoded as UTF-8.
2. **Minimum input**: 50 characters required.
3. **Generation**: runs the 5-step agent pipeline with a progress bar (20% → 40% → 60% → 80% → 90% → 100%).
4. **Display**: shows test cases in expandable cards with filters by test_type and priority.
5. **Session state keys**: `test_suite`, `parsed_requirements`, `requirement_analyses`, `coverage_matrix`, `traceability_matrix`.

### Tab 2: Analytics & Coverage

- 4 metric cards: overall coverage, fully covered, partially covered, not covered.
- Plotly pie chart: coverage distribution (full/partial/none).
- Plotly bar chart: risk distribution (high/medium/low).
- Styled dataframe: per-requirement coverage with color-coded rows (green/yellow/red).
- Filters: by status, sortable by requirement ID / coverage % / test count.

### Tab 3: Export

- **JSON**: full test suite with metadata (export date, counts, coverage).
- **CSV**: flat table with pipe-delimited test steps.
- **Coverage Matrix Excel**: summary section + color-coded requirement rows with gaps.
- **Traceability Matrix Excel**: test↔requirement mappings with risk levels.
- **Comprehensive Report Excel**: multi-sheet workbook (Summary + Test Cases).

### Tab 4: Execute Tests

1. **Configuration display**: shows OrangeHRM URL, username, headless/parallel toggles.
2. **Step 1 — Generate Scripts**: calls `PlaywrightScriptGenerator.generate_all_scripts()`, shows generated code in expandable sections with download buttons.
3. **Step 2 — Execute**: validates script paths exist on disk, runs via `PlaywrightRunner.run_tests()`, shows progress bar.
4. **Step 3 — Results**: metrics (total/passed/failed/duration), pass-rate progress bar, per-test expandable details with errors, downloadable HTML report.

---

## 9. JIRA Integration (`integrations/jira_client.py`)

Functional but requires configuration. Capabilities:

| Method | Description |
|---|---|
| `fetch_ticket(ticket_id)` | GET `/rest/api/3/issue/{id}` — returns ticket JSON |
| `push_test_cases(test_cases, parent_id)` | POST `/rest/api/3/issue` — creates JIRA issues per test case |

- Auth: basic auth with email + API token.
- Test case payload: maps to JIRA fields (project key hardcoded as "PROJ", issue type "Test").
- Not wired into the Streamlit UI — available for programmatic use.

---

## 10. Utilities

### 10.1 `utils/openai_helper.py`

Single function `create_openai_client(api_key, base_url)` — creates `OpenAI` client instance. If `base_url` is provided (OpenRouter), passes it to the constructor.

### 10.2 `utils/exporter.py` — Exporter Class

| Method | Returns | Purpose |
|---|---|---|
| `export_to_json(test_suite)` | `str` | JSON string for Streamlit download |
| `export_to_csv(test_suite)` | `str` | CSV string for Streamlit download |
| `export_to_json_file(test_suite, path)` | `bool` | Write JSON to disk |
| `export_to_csv_file(test_suite, path)` | `bool` | Write CSV to disk |
| `export_coverage_matrix_excel(matrix)` | `bytes` | Excel with summary + color-coded rows |
| `export_traceability_matrix_excel(matrix)` | `bytes` | Excel with test↔requirement mappings |
| `export_comprehensive_report(suite, cov, trace, analyses)` | `bytes` | Multi-sheet Excel workbook |

All Excel exports use openpyxl with styled headers (blue fill, white font), status-based row coloring, and adjusted column widths.

### 10.3 `utils/logger.py`

Defines `setup_logger()` which configures Loguru with:
- Console output (colorized, structured format).
- Rotating file output (`logs/app_YYYY-MM-DD.log`, 1-day rotation, 7-day retention).

Note: `setup_logger()` is exported via `utils/__init__.py` but is never called anywhere in the application. All modules use Loguru's default logger directly via `from loguru import logger`.

---

## 11. End-to-End Data Flow

```
User Input (text/file)
    │
    ▼
RequirementParser.run(text)
    │  → Dict: {requirement_id, functional_requirements[], non_functional_requirements[],
    │           edge_cases[], acceptance_criteria[], dependencies[]}
    ▼
RiskAnalyzer.run(parsed_reqs)
    │  → List[RequirementAnalysis]: one per requirement (func + non-func + edge),
    │    each with Requirement object (REQ_001...) + risk_score + risk_factors
    ▼
ScenarioGenerator.run(parsed_reqs)
    │  → List[Dict]: scenarios with SC_001... IDs, covered_requirements[REQ_XXX]
    ▼
TestCaseGenerator.run(scenarios)
    │  → List[TestCase]: TC_001... with requirement_id, test_steps, expected_result
    ▼
ValidationAgent.run(test_cases, parsed_reqs)
    │  → TestSuite: deduplicated test cases + coverage_percentage
    ▼
CoverageMatrixGenerator.generate_coverage_matrix(test_cases, requirement_analyses)
    │  → CoverageMatrix: per-requirement coverage status, gaps, risk metrics
    ▼
CoverageMatrixGenerator.generate_traceability_matrix(test_cases, requirement_analyses)
    │  → TraceabilityMatrix: bi-directional test↔requirement mapping
    ▼
┌─────────────────────────────────────────────────────┐
│  All stored in Streamlit session_state              │
│  Available for: display, export, script generation  │
└─────────────────────────────────────────────────────┘
    │
    ▼ (optional)
PlaywrightScriptGenerator.generate_all_scripts(test_cases)
    │  → Python test files in generated_scripts/
    ▼
PlaywrightRunner.run_tests(script_paths)
    │  → {total, passed, failed, duration, tests[]}
    ▼
ReportGenerator.generate_report(results)
    │  → HTML report in test_results/reports/
    ▼
Streamlit displays results + download buttons
```

---

## 12. Error Handling & Fallback Strategy

Every agent implements a two-tier approach:

| Tier | Trigger | Behavior |
|---|---|---|
| **Primary** | LLM returns valid JSON | Parse, validate, normalize, return structured data |
| **Fallback** | LLM call fails, JSON parse fails, or validation fails | Use heuristic/template-based generation |

Specific fallbacks:
- **RequirementParser**: line-by-line section detection (looks for "functional requirement", "non-functional", "acceptance" headers), splits on bullet markers.
- **RiskAnalyzer**: keyword matching against risk dictionaries (e.g., "payment" → high, "display" → low).
- **ScenarioGenerator**: creates 1 scenario per functional requirement + 1 negative + edge cases + performance.
- **TestCaseGenerator**: generates template test steps based on test_type (functional/negative/edge_case/performance).
- **PlaywrightScriptGenerator**: generates template script with module navigation based on keyword detection in test steps.

---

## 13. Key Design Decisions

1. **OpenRouter as LLM backend**: the project uses OpenAI's SDK but routes through OpenRouter via `OPENAI_BASE_URL`, allowing model flexibility without code changes.

2. **Sequential agent pipeline**: each agent depends on the previous agent's output. CoverageMatrixGenerator runs sequentially after ValidationAgent within the same UI step (Step 5/5), not in parallel — both consume the same test_cases and requirement_analyses.

3. **One LLM call per scenario for test case generation**: rather than batching all scenarios into one prompt, each scenario gets its own LLM call. This keeps prompts focused and within token limits but increases API calls.

4. **One LLM call per requirement for risk analysis**: same rationale — individual analysis per requirement for precision.

5. **Subprocess-based test execution**: Playwright tests run via `subprocess.run(["python", "-m", "pytest", ...])` rather than in-process. This isolates test execution from the Streamlit process and leverages pytest's reporting ecosystem.

6. **OrangeHRM as default test target**: all generated Playwright scripts target the OrangeHRM demo site. The script generator's prompts, selectors, and template fallbacks are OrangeHRM-specific.

7. **Pydantic for validated outputs, plain dicts for intermediate data**: final outputs (TestCase, TestSuite, RequirementAnalysis, CoverageMatrix, TraceabilityMatrix) are Pydantic models. However, intermediate data between agents uses plain Python dicts — RequirementParser returns `Dict[str, Any]` and ScenarioGenerator returns `List[Dict[str, Any]]`. Pydantic validation kicks in at the TestCaseGenerator (creates TestCase objects) and RiskAnalyzer (creates RequirementAnalysis objects).

8. **Session state for cross-tab data sharing**: Streamlit's `st.session_state` holds all generated artifacts, enabling the Analytics, Export, and Execute tabs to access data produced in the Input tab.

---

## 14. Sample Input → Output

**Input** (from `samples/sample_requirement.txt`):
```
Requirement ID: REQ-2026-001
Title: User Authentication System
Functional Requirements:
1. User Registration — email/password, complexity rules, email verification, no duplicates
2. User Login — email/password, 5-attempt lockout, 30-min timeout, remember me
3. Password Management — reset via email, 1-hour expiry, change when logged in, no reuse of last 5
Non-Functional: bcrypt hashing, HTTPS, MFA, 2-second login, 1000 concurrent users, clear errors, responsive UI
```

**Output pipeline produces**:
- ~12 functional requirements + ~6 non-functional + edge cases parsed
- Each scored with risk (high for auth/security, medium for UI)
- ~8–12 test scenarios (happy path login, invalid credentials, account lockout, password reset, MFA, performance)
- ~8–12 detailed test cases with steps, expected results, acceptance criteria
- Coverage matrix showing which requirements have tests and which have gaps
- Traceability matrix linking TC_001↔REQ_001, TC_002↔REQ_002, etc.
- Playwright scripts targeting OrangeHRM login/admin modules
- HTML execution report with pass/fail results and screenshots
