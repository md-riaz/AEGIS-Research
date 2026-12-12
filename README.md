# AEGIS: A Constraint-Based Architecture for Safe LLM-Assisted Natural Language Analytics

**AEGIS** *(Analytics Engine with Guaranteed Injection Safety)* — a research prototype that converts plain-English reporting requests into dynamic, refreshable dashboard widgets. The LLM never generates SQL; it only extracts intent. A deterministic compiler generates SQL from pre-approved templates.

> Research paper: [`docs/AEGIS_Manuscript.md`](docs/AEGIS_Manuscript.md) · LaTeX source: [`docs/AEGIS_Manuscript.tex`](docs/AEGIS_Manuscript.tex) · Defense guide: [`EXPLAINER.md`](EXPLAINER.md)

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
│   ├── AEGIS_Manuscript.md    # Full research paper (Markdown)
│   └── AEGIS_Manuscript.tex   # Full research paper (LaTeX)
├── EXPLAINER.md               # Visual guide + defense Q&A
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
logic on the same database. See [`evaluation_dataset/`](evaluation_dataset/)
for the datasets, the runners, and the recorded results.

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

The LLM parser and the safety scanner port with **zero** modification. The
compiler required a bounded, one-time generalisation: it had hard-coded the hub
table as the literal string `Order` in six places, which a second schema with a
differently named hub cannot satisfy. Those are now four schema-supplied
constants (`ROOT_HUB_TABLE`, `ROOT_PREFERENCE`, `BRIDGE_SIDES`,
`HUB_RANKING_ORDER_BY`); after that, a new schema is configuration only — a
single `semantic_layer_*.py` module.

This was validated against a **real WooCommerce store**, both offline and
end-to-end:

- **Offline differential.** The semantic layer was driven through the compiler
  and its SQL diffed on the database against WooCommerce Analytics' own logic,
  matching on **10/10** business questions
  (`evaluation_dataset/woocommerce_port_validation.py`).
- **Live end-to-end (Study 2).** The full pipeline — live LLM parser included —
  was run over a thirty-two-question answerable set and a twenty-one-question
  boundary set. It answered and matched the oracle on **32/32** answerable
  questions and refused **21/21** boundary ones (19 reject, 2 clarify), with the
  parser and safety layer unchanged from the nopCommerce deployment
  (`evaluation_dataset/woocommerce_study2.py`).

See
[`docs/analysis/woocommerce_port_feasibility.md` §13](docs/analysis/woocommerce_port_feasibility.md),
Manuscript §6.8, and
[EXPLAINER.md § Adding a New Schema](EXPLAINER.md#9-adding-a-new-schema-eg-woocommerce)
for the step-by-step guide.

---

## Research Paper

The full manuscript (`docs/AEGIS_Manuscript.md`) covers:

- Formal safety model and threat boundary (§4.2–4.3)
- Semantic layer design and structured intent validation (§4.4–4.5)
- SQL compilation with BFS join resolution (§4.7)
- Prototype evaluation against 4 baselines (§6)
- Cross-schema generalization to WooCommerce (§6.8)
- Limitations and future work (§8)

The WooCommerce second-schema port is documented in full in
[`docs/analysis/woocommerce_port_feasibility.md`](docs/analysis/woocommerce_port_feasibility.md)
(10/10 offline parity against WooCommerce Analytics, plus live Study 2: 32/32
answerable matched, 21/21 boundary refused).

For committee Q&A preparation, architecture diagrams, and a complete walkthrough of a query through all 7 stages, see [`EXPLAINER.md`](EXPLAINER.md).

## Thesis Book Generator

The thesis book DOCX/PDF generator and versioned figure workflow live in
[`docs/scripts/thesis_book_generator/`](docs/scripts/thesis_book_generator/README.md).

That README documents:

- DOCX rebuild command
- Word COM PDF export expectation
- Mermaid source files for regenerable diagrams
- Mermaid CLI rendering through host Chrome
- Python/PIL figure generation for deterministic charts
