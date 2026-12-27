# AEGIS: A Constraint-Based Architecture for Safe LLM-Assisted Natural Language Analytics

**AEGIS** *(Analytics Engine with Guaranteed Injection Safety)* — a research prototype that converts plain-English reporting requests into dynamic, refreshable dashboard widgets. The LLM never generates SQL; it only extracts intent. A deterministic compiler generates SQL from pre-approved templates.

> Thesis: [`docs/AEGIS_Thesis_Final_Md_Riaz.pdf`](docs/AEGIS_Thesis_Final_Md_Riaz.pdf) · Defense slides: [`docs/scripts/Md_Riaz_Final_Defense_0322310105101024.pdf`](docs/scripts/Md_Riaz_Final_Defense_0322310105101024.pdf) · Journal manuscript: [`docs/AEGIS_Manuscript.md`](docs/AEGIS_Manuscript.md)

---

## The Problem

Business users often need report combinations that are not already available as fixed dashboard screens. Existing NL-to-SQL tools let the LLM generate SQL directly, which creates security and consistency risks: the model can be prompted into producing unsafe queries, it may hallucinate column names, and there is no way to enforce consistent business metric definitions.

---

## How AEGIS Works

```
Natural Language Query
        │
        ▼
┌─────────────────────┐
│  Stage 1 — LLM      │  ← ONLY AI stage. Output: typed JSON (no SQL)
│  Intent Extraction  │    LLM never sees schema DDL
└─────────────────────┘
        │
        ▼  ── Pydantic validation gate ──────────────────────────────
        │
┌─────────────────────┐
│  Stage 2–7          │  Fully deterministic. No AI.
│  Deterministic      │  Structured intent validation → Semantic mapping →
│  Pipeline           │  Permission rewriting → SQL compilation →
│                     │  Visualization selection → Widget persistence
└─────────────────────┘
        │
        ▼
  Dashboard Widget
```

The LLM maps vague user language into a typed intent over a **closed vocabulary** of approved metrics and dimensions defined in the semantic layer. AEGIS validates that structured intent before planning and compilation. The original request text is retained only for narrow safety/scope cues such as write operations, direct secret requests, and explicit prediction or causal-analysis requests outside the SQL-only prototype. SQL is assembled from parameterized templates by the compiler, not by the model.

---

## Quick Start

```bash
# Clone and install
git clone https://github.com/md-riaz/AEGIS-Research.git
cd AEGIS-Research
pip install -r requirements.txt

# Configure (copy and fill in your LLM provider and DB credentials)
cp .env.example .env

# Run with Docker (recommended). The MySQL container seeds the `aegis`
# database from database/schema.sql, database/mock_data.sql, and
# database/3_refresh_dates.sql on first startup.
docker compose up --build
# Dashboard: http://localhost:8765

# Check app + seeded database health
curl http://localhost:8765/api/health

# Optional Docker seed smoke test; this does not call the LLM
docker compose --profile smoke run --rm smoke

# Or run locally
python run_demo_server.py
```

### Reading the decision log

Every question opens a log on the page with the five steps used to explain
AEGIS: the form the model fills, the check of every name, the assembled SQL,
the checked and executed query, and the saved report. CLARIFY and REJECT are
shown as decisions, with the later steps marked "Not reached". A database or
model failure is shown separately as SYSTEM ERROR. The **Log** button on a
saved report opens its log again. The server prints the same steps:

```bash
docker compose logs -f aegis
```

`tests/test_trace.py` replays recorded model replies, so it checks everything
after the model and not what the live model returns.

If another local app is already using port `8765`, set `AEGIS_PORT` before
starting the server. For Docker, this changes the host port while the app still
listens on `8765` inside the container:

```bash
AEGIS_PORT=8766 python run_demo_server.py
AEGIS_PORT=8766 docker compose up --build
```

---

## LLM Provider Setup

AEGIS supports **any OpenAI-compatible API** — Groq, OpenRouter, OmniRoute, a local Ollama instance, or any other provider that speaks the `/v1/chat/completions` protocol.

### Option A — Generic OpenAI-compatible provider (recommended)

Set three variables in `.env` and AEGIS will route all LLM calls through that endpoint, regardless of model name:

```env
LLM_BASE_URL=https://api.groq.com/openai/v1   # your provider's base URL
LLM_API_KEY=your_api_key_here
LLM_MODEL=llama-3.1-8b-instant                # any model the endpoint accepts
```

Examples for common providers:

| Provider | `LLM_BASE_URL` | Notes |
|----------|----------------|-------|
| [Groq](https://console.groq.com) | `https://api.groq.com/openai/v1` | Free tier available |
| [OpenRouter](https://openrouter.ai) | `https://openrouter.ai/api/v1` | Routes to GPT-4, Claude, Llama, etc. |
| OmniRoute / custom | `http://localhost:20128/v1` | Self-hosted gateway |
| [Ollama](https://ollama.com) (local) | `http://localhost:11434/v1` | Fully offline |

Optional rate-limit overrides (defaults are conservative):

```env
LLM_RPM=30    # requests per minute
LLM_RPD=14400 # requests per day
```

### Option B — Groq only

If `LLM_BASE_URL` is **not** set, AEGIS falls back to the Groq-specific path:

```env
GROQ_API_KEY=your_groq_api_key_here
```

If `LLM_BASE_URL` is not set, AEGIS falls back to Groq using `GROQ_API_KEY`.

---

## Project Structure

```
AEGIS-Research/
├── aegis/server/
│   ├── semantic_layer.py      # approved metrics, dimensions, joins and summaries
│   ├── intent_parser.py       # Stage 1: LLM → IntentObject (only AI code)
│   ├── coverage.py            # Stage 2: narrow safety/scope cue detection
│   ├── mapper.py              # Stage 2-3: structured intent grounding + business logic expansion
│   ├── permission_rewriter.py # Stage 4: row-level security WHERE injection
│   ├── compiler.py            # Stage 5: BFS join resolution + template SQL
│   ├── visualization.py       # Stage 6: rule-based chart selection
│   ├── widget_engine.py       # Stage 7: SHA-256 dedup + persistence
│   └── ai_config.py           # LLM provider config and rate limiting
├── database/
│   ├── schema.sql                # nopCommerce table DDL (126 tables, 107 FK constraints)
│   ├── mock_data.sql             # Pre-generated test data
│   ├── generate_data.py          # Synthetic data generator
│   └── generate_mock.py          # Alternative mock data script
├── evaluation_dataset/
│   ├── nopcommerce_500_natural_questions.json  # 500-question breadth corpus
│   ├── nopcommerce_report_semantics.json       # nopCommerce's own 20 admin reports
│   ├── nopcommerce_report_oracles.json         # Oracle queries for those reports
│   └── *_results.json                          # Recorded verification outputs
├── docs/
│   ├── AEGIS_Thesis_Final_Md_Riaz.docx  # Thesis (editable source) with matching PDF
│   ├── AEGIS_Manuscript.md    # Journal manuscript (Markdown)
│   └── scripts/               # Defense slides, their generator and thesis tooling
├── paper/jiis_submission/     # Journal submission package (LaTeX and PDF)
├── run_demo_server.py         # FastAPI server entry point
└── run_demo_cli.py            # CLI pipeline demo
```

---

## Running Tests

```bash
# Unit tests: semantic mapper and SQL compiler
python -m unittest tests/test_mapper.py -v
PYTHONPATH=. python tests/test_compiler.py

# Integration tests (requires running server)
python tests/test_query.py
```

---

## Evaluation

AEGIS is evaluated on two tracks over the nopCommerce e-commerce schema:
a **500-question natural-language corpus** (425 supported requests, 75 boundary
requests that should be declined), and **nopCommerce's own 20 standard admin
reports**, whose result sets are compared against the platform's own report
logic on the same database. The recorded run (11 December 2026,
`gpt-5.6-luna`) answered and executed 421 of the 425 supported questions,
answered none of the 75 boundary questions, and matched 15 of the 20 report
result sets. See [`evaluation_dataset/`](evaluation_dataset/) for the datasets,
the runners, and the recorded results.

```bash
# Breadth — 500 questions end-to-end, live parser
python evaluation_dataset/run_nopcommerce_500_live_benchmark.py

# Breadth — deterministic stages only, no LLM call (regression gate)
python evaluation_dataset/verify_nopcommerce_500_dataset.py

# Fidelity — 20 admin reports: compile, then compare result sets
python evaluation_dataset/verify_report_suite.py
python evaluation_dataset/verify_report_differential.py
```

---

## Deploying on a New Schema

A new schema needs its own semantic layer: approved metrics, dimensions, filters and joins. A different SQL dialect also needs its own compiler templates. The thesis evaluates one schema, nopCommerce on MySQL; a second schema is listed there as future work.

---

## Thesis and Manuscript

The thesis ([Word](docs/AEGIS_Thesis_Final_Md_Riaz.docx), [PDF](docs/AEGIS_Thesis_Final_Md_Riaz.pdf)) and the journal manuscript (`docs/AEGIS_Manuscript.md`) are separate documents, and a change in one does not update the other. Edit the thesis in Word by following the [thesis review workflow](docs/scripts/thesis_review/README.md).

## Historical Thesis Book Generator

[`docs/scripts/thesis_book_generator/`](docs/scripts/thesis_book_generator/README.md)
holds the earlier DOCX generator and the versioned figure sources. It does not
reproduce the submitted thesis.

That README documents:

- DOCX rebuild command
- Word COM PDF export expectation
- Mermaid source files for regenerable diagrams
- Mermaid CLI rendering through host Chrome
- Python/PIL figure generation for deterministic charts
