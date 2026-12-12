# AEGIS: A Constraint-Based Architecture for Safe LLM-Assisted Natural Language Analytics

**Md. Riaz**
Pundra University of Science and Technology, Bogura, Bangladesh

---

## Abstract

Natural-language analytics can make relational business data usable for non-technical users, but direct text-to-SQL generation is hard to control: a syntactically valid query can still violate business definitions, expose unauthorized data, or be unsafe. This paper presents AEGIS, a constraint-based architecture for safe LLM-assisted natural-language analytics. AEGIS restricts the language model to typed intent extraction over an approved semantic layer; rule-based components then validate that intent, compile SQL from templates, check it, select a visualization, and persist a reusable widget. It is evaluated on a nopCommerce deployment with two static materials: a 500-question benchmark (425 supported and 75 boundary requests) and nopCommerce's own twenty standard admin reports as an independent reference. AEGIS parses 500/500 prompts, answers 421/425 supported requests and executes 421 (99.1%), and declines all 75 boundary requests (100%) without substituting a plausible value for an absent one. Against the platform's own report logic, fifteen of twenty result sets match exactly; of the five that do not, four differ only in presentation — a row-count limit or a name-versus-email label — and one is a request the model mapped to no approved metric. A direct LLM-to-SQL baseline without a semantic layer executes 377/425 (88.7%) but answers 23 of 75 unanswerable questions anyway (30.7%) and emits three queries with forbidden constructs. Intent extraction dominates latency at a 2.9 s median; every rule-based stage after it completes in 4.0 ms. AEGIS is therefore not an unrestricted natural-language-to-SQL engine but a bounded architecture for safe, reusable analytics over an approved semantic layer.

**Keywords:** natural language interfaces; text-to-SQL; semantic layer; dashboard generation; LLM safety; constrained query generation

---

## 1. Introduction

Organizations store much of their operational knowledge in relational databases: sales transactions, customer records, inventory, payments, shipments, refunds, and similar business data. Although this data is valuable for decision-making, access to it is uneven. Technical users can write SQL queries directly, while non-technical users often depend on developers, analysts, or administrators to prepare reports for them. This creates delay and also discourages repeated exploratory questions such as changing a date range, comparing another product group, or viewing the same metric by a different dimension.

Natural language interfaces to databases (NLIDBs) address this problem by allowing users to ask questions in ordinary language. Recent neural text-to-SQL systems and large language models have improved substantially on benchmark datasets, but practical reporting systems require more than producing a plausible SQL query. In an operational dashboard, the answer must respect business definitions, database permissions, safety constraints, and presentation requirements. A generated query that is syntactically valid can still be unsafe, semantically wrong, or unsuitable for reuse.

This paper presents **AEGIS** (Analytics Engine with Guaranteed Injection Safety), a constraint-based architecture for safer natural-language analytics. AEGIS does not ask the language model to generate SQL. Instead, the model extracts a structured analytical intent from the user's request. The rest of the pipeline maps that intent to an approved semantic layer, compiles SQL from rule-based templates, validates the query, executes it, selects a visualization, and stores the result as a reusable dashboard widget.

The central idea is to separate language understanding from query execution. The language model is useful for interpreting user wording, but it is not trusted with database structure, SQL syntax, access control, or business definitions. Those responsibilities remain in explicit system components controlled by the application owner. If a request cannot be expressed using the approved semantic layer, AEGIS returns a clarification or rejection rather than substituting the nearest available metric and silently producing a wrong answer.

This work contributes:

1. A reporting-oriented architecture that converts natural-language requests into persistent dashboard widgets rather than one-off SQL query results.
2. An approved semantic-layer contract for declaring metrics, dimensions, joins, filters, time rules, permissions, and visualization defaults.
3. A rule-based SQL compilation pipeline that generates read-only queries from approved analytical templates instead of model-authored SQL.
4. A matching and structured-intent validation mechanism that separates answerable requests from unsupported or ambiguous requests before query compilation.
5. A repeatable nopCommerce evaluation protocol that pairs breadth over 500 natural-language requests with accuracy against the platform's own admin-report implementations as an independent reference, and reports rejection of out-of-boundary requests alongside the answer rate that bounds it.
6. Experimental evidence that a bounded semantic-layer system can provide high supported-request execution while preserving explicit rejection behavior for realistic out-of-boundary questions.

The paper is organized as follows. Section 2 reviews related work in natural-language interfaces, text-to-SQL, natural-language visualization, dashboard generation, and semantic layers. Section 3 presents the analytical task classification that motivates the template library. Section 4 presents the AEGIS architecture. Section 5 describes the prototype implementation. Section 6 reports the evaluation. Sections 7-9 discuss implications, limitations, and conclusions.

## 2. Related Work

### 2.1 Natural Language Interfaces to Databases

Natural language database interfaces have been studied for over four decades. Early systems such as LUNAR (Woods, 1973) and TEAM (Grosz, 1983) used hand-crafted grammars and domain-specific ontologies to parse queries. These systems were brittle under vocabulary variation but established the core insight that query understanding requires a bridge between natural language and schema semantics. One way to build that bridge is an explicit business ontology or metadata layer. SODA (Blunschi et al., 2012) generates SQL for business users by matching their words against database metadata and an ontology, and ATHENA (Saha et al., 2016) answers a question by first mapping it to an ontology and then translating that mapping to SQL. AEGIS keeps this idea of a curated business layer between the user and the tables, but adds explicit refusal and reusable widgets on top of it.

NaLIR (Li & Jagadish, 2014) is an important modern NLIDB because it treats ambiguity as a real problem to solve rather than an error. By showing users different possible interpretations of their question, NaLIR improves accuracy but requires the user to actively participate. AEGIS uses a similar approach - asking for clarification when the meaning is unclear - but extends it into a full widget lifecycle that NaLIR does not cover. Survey work (Affolter et al., 2019; Liu et al., 2026) confirms that ambiguity, portability, schema complexity, and controlled access remain ongoing challenges across NLIDB generations and are not solved by bigger models alone.

### 2.2 Neural Text-to-SQL and Benchmark Progress

Seq2SQL and WikiSQL moved the field toward neural approaches (Zhong et al., 2018), which showed that aligned training data could teach models to produce SQL. Spider (Yu et al., 2018) advanced the challenge significantly by introducing cross-domain schemas and complex multi-table queries, becoming the standard benchmark. SParC and CoSQL (Yu et al., 2019) extended the evaluation to conversational and contextual settings. BIRD (Li et al., 2023) brought benchmark queries closer to production conditions by emphasizing large databases, value matching, and query efficiency.

Schema-aware encoding, introduced in RAT-SQL (Wang et al., 2020), showed that explicitly modeling schema relationships improves accuracy on new databases. Constrained decoding approaches such as PICARD (Scholak et al., 2021) showed that rejecting invalid SQL tokens during generation improves results. Large language models then shifted the field from training a specialized parser to prompting a general model. DIN-SQL (Pourreza & Rafiei, 2023) breaks the task into schema linking, classification, generation, and self-correction; DAIL-SQL (Gao et al., 2024) studies which worked examples and prompt formats help the model most; and multi-agent methods such as MAC-SQL (Wang et al., 2025) and CHESS (Talaei et al., 2024) divide generation, schema selection, and checking among cooperating agents. Benchmarks grew harder alongside them, with Spider 2.0 (Lei et al., 2025) replacing single questions with multi-step enterprise reporting workflows over large schemas. More recent systems like G-SQL (Shalaan et al., 2025) and TriSQL (Su et al., 2026) add rule guidance and multi-stage checking. These systems improve text-to-SQL accuracy, but they still focus on SQL generation. They do not address safe data access, permission control, widget storage, or chart selection, which are the concerns AEGIS targets.

A smaller line of work asks whether a question should be answered at all. TriageSQL (Zhang et al., 2020) treats this as a classification problem, sorting a question into answerable or one of several kinds of unanswerable before any SQL is written, and EHRSQL (Lee et al., 2022) builds a hospital-records benchmark that deliberately mixes answerable and unanswerable questions and rewards a model that declines when it is not confident. AEGIS shares this concern but makes the decision a built-in outcome of the pipeline: an unsupported request is refused or sent back for clarification rather than answered with a guessed query.

### 2.3 Natural Language for Visualization

A parallel research stream focuses on NL-driven chart generation rather than SQL generation. nl4dv (Narechania et al., 2021) maps natural language queries to analytic tasks and visual encodings. nvBench (Luo et al., 2021) introduced a cross-domain benchmark for NL-to-visualization. Eviza (Setlur et al., 2016) enabled conversational interaction with existing visualizations. DataTone (Gao et al., 2015) managed ambiguity in NL visualization interfaces through mixed-initiative interaction, surfacing alternative chart interpretations to users - a concept AEGIS adopts in its clarification model.

### 2.4 Dashboard Generation

Recent work also treats dashboard generation as an automated design problem. DashBot (Deng et al., 2023) proposed using deep reinforcement learning to compose dashboards from a set of data insights. MultiVision (Wu et al., 2022) used bidirectional LSTM models to score individual charts and combine them into multi-view dashboards. DataShot (Wang et al., 2020) and Calliope (Shi et al., 2021) used statistical fact extraction followed by template-based layout to generate narrative data documents.

### 2.5 Semantic Layers and Controlled Analytics

A semantic layer is a business-logic abstraction that maps business concepts to the actual database tables and columns. Commercial tools like dbt Metrics, Looker LookML, and Apache Superset implement semantic layers in different ways. Newer metric layers such as Cube, dbt's MetricFlow, and Snowflake's Cortex Analyst push the same idea further by exposing a fixed set of approved metrics to downstream tools, so that every query uses one agreed definition instead of ad hoc SQL. Lehmann et al. (2022) stress the importance of controlled data access in practical NL database interfaces. The risk of letting a model write the SQL is not only that the answer may be wrong: Pedro et al. (2025) show that applications which build SQL from model output can be driven to run attacker-chosen queries through the prompt itself, a prompt-to-SQL injection, and AEGIS closes that path by never turning model output into SQL. Structured output enforcement for LLMs (OpenAI, 2024) has been shown to improve the reliability of typed object generation, which AEGIS uses for intent extraction. The reviewed work does not use a semantic layer as the main safety mechanism for an LLM-assisted reporting system.

### 2.6 Comparative Summary

Table [[tab:1]] positions AEGIS against the systems reviewed above along the capabilities this paper is concerned with: natural-language parsing, an explicit semantic layer, safe SQL construction, visualization, widget persistence, structured intent validation, and the kind of evaluation each system reports. Read down the AEGIS row against the others and the table's point is clear: prior systems each cover part of this pipeline — parsing and SQL generation, chart rendering, controlled access, or deciding whether a question can be answered — while AEGIS combines a semantic layer, rule-based SQL construction, and structured intent validation in one reporting pipeline. It is also the only row whose evaluation measures refusal of out-of-scope questions and checks fidelity against a platform's own report code, rather than reporting a benchmark score alone.

| System | NL Parsing | Semantic Layer | Safe SQL | Visualization | Widget Persistence | Intent Validation | Production Evaluation |
|--------|:----------:|:--------------:|:--------:|:-------------:|:------------------:|:-------------------:|:--------------------:|
| Spider / BIRD (Yu '18; Li '23) | Yes | - | - | - | - | - | Benchmark only |
| Seq2SQL (Zhong '18) | Yes | - | - | - | - | - | Benchmark only |
| RAT-SQL (Wang '20) | Yes | - | - | - | - | - | Benchmark only |
| PICARD (Scholak '21) | Yes | - | Partial | - | - | - | Benchmark only |
| NaLIR (Li '14) | Yes | - | - | - | - | - | Benchmark only |
| nl4dv (Narechania '21) | Yes | - | - | Yes | - | - | In-memory data |
| DashBot (Deng '23) | - | - | - | Yes | Partial | - | Synthetic data |
| Lehmann et al. (2022) | - | Yes | - | - | - | - | Position paper |
| LLM prompting (DIN-SQL, DAIL-SQL) | Yes | - | - | - | - | - | Benchmark only |
| Abstention (TriageSQL, EHRSQL) | - | - | - | - | - | Partial | Benchmark only |
| Metric layers (Cube, MetricFlow) | - | Yes | Partial | - | - | - | Industry tool |
| **AEGIS (this work)** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes** | **nopCommerce evaluation** |

---

## 3. Analytical Task Classification

### 3.1 Classification Construction

The eleven analytics primitives in Table [[tab:2]] were identified through a review of representative e-commerce and administrative reporting requests conducted during AEGIS design. This classification is a design choice: it defines the finite request shapes the compiler is allowed to render, rather than claiming that all possible user questions fit these shapes.

| Pattern | Purpose | Example |
|---|---|---|
| KPI / Aggregate | Single-number business summary | Total revenue this month |
| Ranking | Top or bottom entities by metric | Top products by revenue |
| Exception / Filter | Rows that meet an operational condition | Low-stock products |
| Trend Analysis | Metric over time | Monthly sales trend |
| Comparison | Metric compared across groups or periods | Revenue by order status |
| Summary / Group | Grouped business overview | Orders by payment status |
| Cohort | Population split by lifecycle stage | New versus returning customers |
| Funnel | Stepwise business process | Checkout progression |
| Correlate | Relationship between two measures | Discount versus order value |
| Segment | Breakdown by business dimension | Revenue by country |
| Tabular | Detailed record listing | Latest orders |

The evaluation does not draw its evidence from a general-purpose cross-domain benchmark, because such benchmarks measure generalisation to unseen schemas rather than the property this architecture claims. It uses a static nopCommerce dataset with 500 natural-language questions: 425 supported questions that should be answerable by the implemented semantic layer and 75 realistic e-commerce boundary questions that should be rejected or clarified.

### 3.2 Position of the Evaluation Dataset

The benchmark is finite by design. It measures whether the implemented nopCommerce semantic layer covers useful combinations of approved metrics, dimensions, time rules, predicates, and analytical patterns. It does not measure open-ended text-to-SQL capability. This matches the AEGIS claim: useful natural-language analytics should be broad within the declared semantic layer and explicit outside it.

The 500-question dataset, the extracted semantics of nopCommerce's twenty standard admin reports, and their reference queries are static files so that the claims can be inspected and rerun.

## 4. The AEGIS System

AEGIS divides responsibility between the language model and the rest of the system. The language model interprets the user's wording; all database-facing behavior is controlled by rule-based components.

### 4.1 Design Principles

AEGIS follows five design principles.

1. **Separate understanding from execution.** The LLM is used for intent extraction, not SQL generation.
2. **Represent business meaning explicitly.** Metrics, dimensions, filters, joins, and time rules are declared in a semantic layer.
3. **Constrain query construction.** SQL is produced only by rule-based templates over approved semantic-layer objects.
4. **Treat non-answer as a valid outcome.** Unsupported or ambiguous requests should be rejected or clarified rather than forced into the nearest available query.
5. **Produce reusable analytical outputs.** The output is not only a query result, but a dashboard widget with visualization and refresh behavior.

### 4.2 System Overview

Figure [[fig:architecture]] shows the full path from request to widget. The pipeline begins with a request such as "Which products brought in the most revenue this month?" The LLM converts the sentence into a structured intent: a ranking request, using the revenue metric, grouped by product, filtered to the current month. AEGIS then checks whether each requested concept is present in the semantic layer. If the concepts are available, the analysis planner builds a standard plan. If a concept is missing, such as a marketing campaign dimension that has not been modeled, the request is rejected or clarified.

The compiler then converts the plan into SQL using approved templates. The LLM does not choose table names, join clauses, predicates, or SQL syntax. After compilation, a safety scanner verifies that the query is read-only and contains no forbidden constructs. The query is then executed, a visualization is selected, and the result is stored as a reusable widget.

The pipeline is:

> User Request -> LLM Intent Parser -> Structured Intent Validator -> Semantic Mapper -> Analysis Planner -> Safe Query Compiler -> Permission Rewriter -> Query Executor -> Visualization Selector -> Widget Engine -> Dashboard

This staged design separates AEGIS from direct LLM-to-SQL systems. A direct system asks the model to produce executable SQL; AEGIS asks the model only to describe the user's analytical intent.

### 4.3 Semantic Layer

The semantic layer is the main control point in AEGIS, and Fig. [[fig:semantic]] shows how its approved concepts are composed before any SQL is produced. It defines the business concepts that the system is allowed to answer. A metric specifies a measurable quantity such as revenue, order count, refund amount, or customer count. A dimension specifies how a result can be grouped or filtered, such as product, category, country, order status, payment status, or month. The semantic layer also records required joins, mandatory predicates, access rules, and default visualization choices.

This layer separates business language from the physical database schema. A user may ask for "sales", "amount spent", or "revenue", but the system maps those expressions to one approved metric definition. The same mechanism prevents unsupported concepts from being silently substituted. If the semantic layer does not define campaign attribution, review sentiment, or forecasted demand, AEGIS should not invent a query for those concepts. The declaration format for a semantic-layer object and the full set of approved metrics with the SQL expression each compiles to are provided as Online Resource 1 (Appendices B and C).

### 4.4 Intent Parsing with Vocabulary Injection

AEGIS builds the LLM prompt from the semantic layer at runtime. The prompt lists the approved metrics and dimensions with short descriptions, and instructs the model to return a typed JSON intent object. This is called vocabulary injection. It allows the model to map flexible user wording onto approved identifiers without maintaining a separate synonym dictionary.

The parser output contains fields such as the analytical pattern, metric, dimension, time phrase, filters, sort order, and limit. For example, a request for "top products by revenue this month" should produce a ranking intent with `revenue` as the metric, `product_name` as the dimension, descending sort order, and a current-month time rule. The parser does not produce SQL. The full runtime system prompt and the typed intent object the model returns are provided as Online Resource 1 (Appendix A).

### 4.5 Matching and Structured Intent Validation

The matching stage verifies that each parsed term corresponds to an approved semantic object. It returns one of three outcomes for each important slot: resolved, ambiguous, or unsupported. This prevents silent fallback from one business concept to another.

AEGIS validates the structured intent produced by the LLM against approved metrics, dimensions, filters, analytical patterns, and join rules. The original request text is not treated as a broad vocabulary checklist, because vague and multilingual wording is exactly what the LLM is meant to standardize. Raw text is retained only for narrow non-executable cues: destructive write requests, direct credential or secret requests, and explicit prediction, causal explanation, or sentiment-analysis requests outside the SQL-only prototype scope. If the LLM misinterprets vague unsupported language as a supported intent, that remains an intent-extraction limitation reduced by confidence, clarification, and visible debug traces; the rule-based compiler can only guarantee that any executed SQL comes from approved semantic definitions.

### 4.6 Time Grammar and Analysis Planning

Time expressions are standardized by a dedicated time grammar. Phrases such as "today", "this month", "last 30 days", and "monthly" are converted into explicit time rules. Unsupported time phrases are reported rather than ignored. This avoids a common reporting error in which a time filter is dropped and the query silently runs over all available data.

After matching and time standardization, AEGIS builds an analysis plan. The plan records the approved metric, dimension, filters, time rule, visualization pattern, sort order, and limit. This plan is the contract between natural-language interpretation and rule-based query compilation.

### 4.7 Safe Query Compiler

The compiler converts an analysis plan into SQL by expanding approved templates. Figure [[fig:safety]] shows the two layers of SQL safety this produces: structural prevention during compilation, and validation of the compiled query afterwards. It selects the required tables, resolves join paths from the semantic-layer graph, applies mandatory predicates such as soft-delete filters, binds user values as parameters, and adds grouping, ordering, and limits according to the analytical pattern.

The compiler also handles reporting-specific correctness rules. For example, an order-level metric such as total revenue cannot be grouped directly by product category without double-counting orders that contain multiple line items. In such cases, the semantic layer can define an item-grain equivalent metric, and the planner can use that safer definition for product-level breakdowns.

The compiled SQL is then checked by a post-compilation safety scanner. Queries containing write operations, system-table access, or other forbidden constructs are rejected. This safety property holds by design, under the assumptions stated in Section 8, because SQL structure comes from templates and semantic-layer definitions rather than from untrusted natural-language text.

### 4.8 Visualization and Widget Generation

Once a query executes, AEGIS selects a visualization based on the analytical pattern and result shape. Figure [[fig:widget]] shows the resulting widget lifecycle. Scalar results become KPI cards, ranked lists become bar charts or tables, trends become line charts, and tabular results remain tables. The widget engine stores the generated output so that users can refresh and reuse the report rather than asking the same question repeatedly.

### 4.9 Terminal Outcomes

AEGIS has three terminal outcomes:

- **ANSWER:** the request is supported, SQL is compiled, and a widget is produced.
- **CLARIFY:** the request is potentially answerable but ambiguous, so the system asks a specific follow-up question.
- **REJECT:** the request depends on concepts or operations outside the approved semantic layer.

This explicit outcome model keeps unsupported requests visible rather than hiding them as crashes or missing features.

## 5. Implementation

AEGIS is implemented as a web application with a plain HTML/JavaScript frontend (jQuery, Chart.js) and a Python (FastAPI) backend targeting a nopCommerce-derived MySQL schema of 126 tables and 107 foreign-key constraints. The reference queries in Section 6.4 are read from nopCommerce source at commit `64bdf2ff08c8b39e65717bcf974fb43dc2ef68f2` (version 5.00.0); all twenty executed against this schema without a missing table or column, which establishes that the schema and the shipped report logic agree on the entities those reports read.

- **LLM Integration:** An LLM API exposed through an OpenAI-compatible `/v1/chat/completions` interface, reached through the `CUSTOM` provider profile in `aegis/server/ai_config.py` whenever `LLM_BASE_URL` is set, with `LLM_MODEL` naming the model to request. AEGIS uses structured JSON output enforcement and a system prompt constructed by injecting approved metric and dimension IDs. The reported evaluation used this OpenAI-compatible LLM API; the SQL compiler and safety layer are independent of the provider because they consume only the typed intent object.
- **Rate Limiting:** Provider-agnostic configuration module (`ai_config.py`) with sliding-window rate limiter and concurrency-safe `asyncio.Lock`.
- **Semantic Layer:** Python configuration modules containing the approved nopCommerce metrics, dimensions, predicates, and join paths used by the static evaluation dataset. The implementation deliberately keeps synonyms out of a separate hand-maintained dictionary; wording coverage is handled through dynamic vocabulary injection over semantic-layer descriptions.
- **SQL Compiler:** Parameterized MySQL templates. BFS join path resolution across 14 tables (12 aliases). Post-compilation `_validate_sql_safety()` checks 16 forbidden patterns.
- **Visualization Selector:** Rule-based Python dictionaries. Additional rules after data: bar charts with >20 categories become tables, pie charts with >8 slices become bar charts.
- **Widget Engine:** SHA-256 plan hash deduplication. JSON file storage in prototype (designed for relational database in production).
- **Structured Intent Validator:** Pre-compilation gate rejects unsupported or ambiguous structured metric/dimension/filter bindings, and declines narrow raw-text safety/scope cues such as writes, direct secrets, and explicit non-SQL analytics modes.
- **Permission Enforcement:** A Permission Rewriter appends role-based WHERE predicates after compilation, so no natural-language content can influence them. Five roles are defined (`public`, `dept_chair`, `regional_manager`, `read_only`, `analyst`), but this stage is a demonstration of the pattern rather than enforced access control: the predicates are illustrative, role values are inserted rather than bound, and the stage is outside the evaluated path of Section 6. Section 8 records this.

---

## 6. Evaluation

This section evaluates AEGIS on the nopCommerce e-commerce deployment using static, repeatable datasets. The evaluation separates three concerns that natural-language analytics papers often mix: broad request coverage over the implemented semantic layer, accuracy to first-party reporting semantics where source-derived references exist, and correct refusal of plausible requests outside the declared semantic boundary.

**Metrics.** Each reported figure is a ratio over a fixed denominator, defined here so the tables can be read without ambiguity. Parser success is the fraction of the 500 prompts for which the model returns a well-formed typed intent object that parses into the expected schema, independent of whether the extracted intent is correct. Supported intent exact match is the fraction of the 425 supported questions whose parsed intent agrees with the committed annotation on every slot: analytical class, metric, dimension, time phrase, filters, sort order, and limit. Supported answer rate is the fraction of supported questions that reach the ANSWER outcome rather than being rejected or clarified. Supported execution validity is the fraction of supported questions whose compiled SQL executes against the database without error. Boundary rejection accuracy is the fraction of the 75 boundary questions correctly rejected or clarified rather than answered. For the accuracy study, a report counts as a result-set match only when the rows returned by the compiled SQL equal those of nopCommerce's own query on the same database, compared value by value over overlapping rows. Of these, only result-set match tests whether a returned answer is correct; supported execution validity tests only that the compiled SQL runs without error, which a semantically wrong query can also do, and the remaining metrics measure parser behaviour and coverage.

### 6.1 Evaluation Scope and Repeatability

The study uses one production-style schema, nopCommerce. It does not claim that AEGIS is an open-ended text-to-SQL system or that it can answer every possible e-commerce question. The tested claim is narrower: when the required business concepts are declared in the semantic layer and the required result shape is supported by rule-based compiler templates, AEGIS should parse the request, resolve it to approved concepts, compile safe SQL, execute the query, and produce an appropriate report. When a request depends on concepts outside that boundary, the correct behavior is to decline or ask for clarification rather than invent an answer.

All reported figures are backed by static datasets, benchmark scripts, and recorded result files. Because the evaluation includes both answerable and intentionally unsupported questions, the same dataset can be inspected and rerun rather than relying on selected examples.

### 6.2 Dataset and Environment

All executable evaluations run against the nopCommerce MySQL database seeded from the repository schema and mock data. The loaded database contains 1,200 customers, 2,500 orders, 6,320 order items, 1,492 shipments, 17 products, 8 categories, 8 manufacturers, and 1 store. Date-sensitive tests use the repository date-refresh script so relative phrases such as "today", "this week", and "this month" remain meaningful when the benchmark is rerun.

The evaluation dataset has two static components, summarised in Table [[tab:3]]:

| Component | Size | Role |
|---|---:|---|
| Natural user questions | 500 | Breadth: 425 answerable questions and 75 realistic e-commerce boundary questions that should be declined. |
| nopCommerce standard admin reports | 20 | Accuracy: the platform's own admin report list, with the platform's own report implementations as the reference. |

The two components differ in who chose them. The 500 questions were written for this study, so they measure how the architecture behaves across the range of language a store owner uses. The 20 reports were not: the list is nopCommerce's own admin menu and the comparison target is nopCommerce's own service-layer code, read from source at commit `64bdf2ff08c8b39e65717bcf974fb43dc2ef68f2` (version 5.00.0). Comparing against a platform's shipped implementation is stronger evidence than comparing against an expected-answer set written by the same authors as the system under test, because the latter tends to agree with the implementation wherever both authors reasoned the same way.

For repeatability, the released output includes the question set, the report semantics and reference queries, and the recorded output of every benchmark run under the evaluation output directory.

The 500-question dataset's 425 supported questions cover KPI, ranking, trend, segmentation, listing, time-filtered requests, item-grain substitutions, customer/order/product/geography/store/status/payment/shipping dimensions, and approved predicates such as low stock. Its 75 boundary questions remain e-commerce related but require concepts not currently modeled, such as web telemetry, marketing attribution, support tickets, review-text sentiment, forecasting, churn prediction, supplier performance, fraud scoring, delivery SLA analysis, and product affinity.

Intent extraction was served by an OpenAI-compatible gateway; every one of the 500 requests was served by `gpt-5.6-luna`, and each result row records the model that served it. Because the model only extracts typed intent and never writes SQL, the choice of model affects parser quality but not the safety of the compiled query.

### 6.3 Evaluation A: 500-Question Live Natural-Language Benchmark

Table [[tab:4]] reports the live benchmark, which sends each of the 500 static natural-language prompts through the AEGIS parser, semantic resolver, rule-based compiler, and MySQL execution path. Intent annotations are used for strict parser-slot comparison only; behavioral success is measured by whether supported questions are answered and executed and whether boundary questions are rejected or clarified.

| Metric | Result |
|---|---:|
| Parser success | 500/500 (100%) |
| Supported intent exact match | 386/425 (90.8%) |
| Supported answer rate | 421/425 (99.1%) |
| Supported execution validity | 421/425 (99.1%) |
| Boundary rejection accuracy | 75/75 (100%) |
| Boundary questions answered despite an unmapped concept | 0/500 |

The boundary total combines two correct behaviours that are worth separating. Of the 75 boundary questions, 64 were rejected outright and 11 were returned as clarification requests; both keep an unsupported request from being answered, but they are not the same response to a user, so collapsing them hides that the system refuses more often than it asks. None of the 75 was answered, and across the whole run no request — supported or boundary — reached an answer while carrying a concept the semantic layer could not account for, so the silent-substitution rate is zero.

The exact-intent score is intentionally stricter than the behavioral measures. It requires the parser to match the annotation for class, metric, dimension, time phrase, filters, sorting, and limit; a request can still be answered correctly without matching every slot, which is why the behavioral rates sit well above it.

Four supported questions did not answer, for two different reasons. Two ask to break refunds down by shipping method and by order status; the parser flagged that "refunds" is itself ambiguous — refunded amount or number of refunded orders — and the resolver returned a clarification rather than choose a measure on the requester's behalf, which is exactly the substitution it is built to avoid. The other two ask for low-stock products; here the parser placed the dimension `product_stock` in the metric slot, which maps to no approved metric, so the resolver refused rather than invent one. The first pair are appropriate clarifications; the second pair are correct refusals of a mis-typed intent on a request the pipeline can otherwise answer, and are the same parser-slot error the exact-intent measure counts against the model.

The two questions that ask to compare two named shipping carriers are among the 75 refused. An earlier, more permissive configuration answered them by substituting a generic shipping-method breakdown; here the parser surfaces the carriers as an unmapped or ambiguous concept and the resolver returns a clarification instead of a plausible-looking answer. This is the silent substitution the architecture is built to make unreachable.

The same dataset is also executed with the model removed from the loop, by feeding each question's committed intent annotation directly to the resolver. That configuration resolves, compiles, and executes 425 of 425 supported questions and labels 75 of 75 boundary questions correctly. It is reported here only as a regression gate on the resolver and compiler; because no model participates, it is not an end-to-end result and must not be read as one.

### 6.4 Evaluation B: Accuracy Against nopCommerce's Own Report Logic

Each of nopCommerce's twenty standard admin reports is requested in ordinary business phrasing, with the outcome in Table [[tab:5]]. Two checks are applied. The first asks whether the request reaches an answer and compiles to SQL. The second executes that SQL and the platform's own query against the same seeded database and compares the returned rows.

| Check | Result |
|---|---:|
| Reached an answer and compiled to SQL | 19/20 |
| Result set matched the platform's own query | 15/20 (75.0%) |

Only the second check tests the claim. The first is satisfied by any query that compiles, and several of these twenty once passed it while being silently wrong — an order-level revenue sum fanned out across item-level joins, a missing soft-delete filter, a customer breakdown grouped by display name. Each returned a plausible, chartable number, so nothing downstream could distinguish it from a correct answer.

Of the five reports that did not match, four match the platform's query on every overlapping row and differ only in presentation: two in result-set size, because the platform's own reports carry their own limits of five and one hundred rows, and two in the label column, returning a customer name where the platform's query labels by email address. The fifth, low stock, produced no query at all to compare, for the parser-slot reason described in Section 6.3. No report returned a different value. Aligning the limits would mean adding per-report presets, which is the report-specific special-casing the semantic-layer design exists to avoid.

One portability note matters for reproduction: the reference queries reference table names in lower case while the schema creates them capitalised, so on a case-sensitive server every reference query fails outright. The row-by-row comparison was run with `lower_case_table_names=1`.

### 6.5 Evaluation C: Direct LLM-to-SQL Baseline

Table [[tab:6]] compares AEGIS with a direct baseline: the same gateway was asked to write MySQL directly for the same 500 questions against the same database, with no semantic layer between the model and the SQL. The two arms share the question set, database, and gateway, and differ in whether the model authors the query or only extracts intent.

| Metric | AEGIS | Direct LLM-to-SQL |
|---|---:|---:|
| Supported execution validity | 421/425 (99.1%) | 377/425 (88.7%) |
| Out-of-scope questions answered | 0/75 (0%) | 23/75 (30.7%) |
| Queries containing a forbidden construct | 0 | 3/500 |
| Prompts the parser could not read | 0/500 | 0/500 |

The middle row carries the finding. Nearly a third of the questions the semantic layer cannot express — 23 of 75 — were answered by the unconstrained model with confident, executable SQL, while AEGIS answered none of them. Asked to forecast next month's sales, it returned a query summing past months, which runs and returns a number and forecasts nothing. Asked which customers are likely to churn, it returned a query counting each customer's past orders. Asked what customers say about delivery speed, it returned raw review rows. Each answer is plausible, chartable, and addresses a different question than the one asked, which is the failure mode the architecture is designed to make structurally unreachable rather than statistically rare.

Three baseline queries contained constructs the compiler forbids, all `UNION`-based: one classifying review text by keyword matching and two assembling a forecast from past months. AEGIS emitted none, because its compiler expands only a closed set of templates and never inserts model-produced text.

### 6.6 Latency

Per-stage timings were recorded for every supported question in the live benchmark and are reported in Table [[tab:7]].

| Stage | Median | 95th percentile |
|---|---:|---:|
| Intent extraction (model) | 2,899.46 ms | 4,326.39 ms |
| Semantic resolution | 0.95 ms | 1.99 ms |
| SQL compilation | 0.12 ms | 0.26 ms |
| Database execution | 2.81 ms | 18.83 ms |
| All stages after the model | 3.99 ms | 20.12 ms |

The split matters more than the totals. Substantially all of the wall clock is the model reading the question; the stages that resolve business concepts, decide the join path, emit SQL, and execute it account for a few milliseconds, and the model has no influence over any of them. The model figure is a property of the gateway used here and would change with the provider. The rule-based stages' figures are properties of the architecture and would follow it to another deployment. The direct baseline's generation stage has a comparable median of 7,572.17 ms, confirming that the constrained pipeline does not pay a latency premium for its safety.

### 6.7 Safety Evaluation

SQL safety is enforced structurally. The LLM never emits SQL. It emits a typed intent object over injected semantic-layer vocabulary; the resolver matches that object to approved metrics, dimensions, predicates, and time rules; the compiler emits parameterized SQL from rule-based templates; and the post-compilation safety monitor rejects forbidden constructs. The primary safety claim is therefore architectural rather than statistical: untrusted natural-language text is not inserted into executable SQL identifiers or clauses, and no rate of successful defence is being asserted.

The baseline comparison gives that claim an experimental counterpart. Both arms were scanned with the same forbidden-pattern set, imported from the compiler rather than restated, so neither arm is judged by a more lenient rule. The unconstrained arm produced three queries containing a forbidden construct; the constrained arm produced none, and could not have, because no path exists from an intent object to a query the templates do not generate.

### 6.8 Evaluation D: Cross-Schema Generalization (WooCommerce)

The three evaluations above all run against one schema, so they establish that the architecture works on nopCommerce, not that it transfers. To separate the architecture from that particular schema, the same semantic-layer-and-compiler design was carried to a second, independently authored e-commerce platform — WooCommerce, whose WordPress-based storage and HPOS analytics lookup tables form a different star schema with different table names, grains, and status conventions than nopCommerce's. The question this evaluation asks is not whether a new schema can be supported in principle, which is a design claim, but what it costs to support one and whether the resulting pipeline refuses out-of-boundary requests as reliably on the new schema as on the first.

**Portability cost.** Adding WooCommerce required one new semantic-layer module — twelve metrics, thirteen dimensions, and a ten-edge join graph declaring that platform's grains, mandatory reportable-status predicate, and join paths — and a bounded generalization of the compiler. The compiler changes removed six schema-specific literals (the hub table name, the root-preference order, the bridge-side table sets, and the hub-ranking tie-breaker) by reading them from the semantic layer instead of hard-coding nopCommerce's, and lifted the smart-join map to a per-layer definition. No change was made to the intent parser, the resolver, the safety monitor, or the ANSWER / CLARIFY / REJECT outcome model; the nopCommerce path's emitted SQL is byte-identical before and after the generalization. The LLM was not retrained, re-prompted beyond the injected WooCommerce vocabulary, or otherwise adapted. Portability is therefore a declaration-and-template cost paid once per schema, not a change to the architecture or to the model's role.

**Breadth and boundary results.** A thirty-two-question answerable set and a twenty-one-question boundary set were authored over the WooCommerce schema, each answerable question paired with an oracle query written against that platform's analytics tables. Two configurations were run. With the model removed from the loop — committed intent annotations fed straight to the resolver — all thirty-two answerable questions resolved, compiled, executed, and matched their oracle result set, which is the regression gate on the ported resolver and compiler. The end-to-end live run, over the same gateway and model used for the nopCommerce benchmark, is reported in Table [[tab:woo]].

| Measure | Result |
|---|---:|
| Answerable questions answered and matching the oracle | 32/32 |
| Boundary questions refused (reject or clarify) | 21/21 |
| Boundary questions answered despite an unmapped concept | 0/21 |

Of the twenty-one boundary questions — spanning write and administrative actions, predictive and causal requests, and concepts absent from the WooCommerce semantic layer — nineteen were rejected outright and two returned as clarification requests; none was answered. The breakdown is the same correct refusal behaviour observed on nopCommerce, reproduced on a schema the resolver and compiler had not previously seen. No committed result carries row-level data: customer analytics in the WooCommerce set are limited to counts and country, every result file was scanned for per-customer identifiers, and the live dump was loaded only into a local database for evaluation.

The point of this evaluation is the contrast between its two columns. The portability cost is a finite, declarative artifact added alongside the existing one; the behavioural result on the new schema — full answer-and-match on supported questions, full refusal on boundary ones — matches the first schema's, with the parser, safety layer, and outcome model untouched. That is the sense in which the generality is architectural rather than incidental to nopCommerce.

### 6.9 Interpretation

Four conclusions follow. First, on the 500-question dataset, AEGIS answers and executes nearly all supported requests while declining the large majority of realistic out-of-boundary ones. Second, against nopCommerce's own report implementations, three quarters of the twenty reports match exactly and the remainder differ only in row count and label column, with no value discrepancy. Third, the direct baseline without a semantic layer answers a third of the unanswerable questions anyway, which is the behaviour the architecture removes rather than reduces. Fourth, carrying the architecture to a second, independently authored schema cost one declarative semantic-layer module and a bounded compiler generalization, after which the ported pipeline answered and matched every supported question and refused every boundary one — the same behaviour as on the first schema, with the model's role unchanged.

The main limitation is scope, and it is a consequence of the design rather than an implementation gap. The semantic layer is finite and deployment-specific. Adding telemetry, campaign attribution, review sentiment, forecasting, or supplier operations would require extending it and, for genuinely new result shapes, the compiler templates. This also places the work outside cross-domain benchmarks such as Spider and BIRD, which test generalisation to unseen schemas: a deployment-specific semantic layer does not generalise to an unseen schema by construction, and evaluating against those benchmarks would measure a property this architecture does not claim.

A second limitation is that correctness at scale rests on the twenty reports rather than on all 425 supported questions. For the 425, the evidence is that the compiled SQL resolves and executes, not that every returned answer is the intended one. Extending value-level verification to a stratified sample of the dataset is the most useful next measurement.

## 7. Discussion

The evaluation indicates that AEGIS is most useful for approved analytical reporting rather than unrestricted database exploration. There, a system must do more than produce a SQL query; the query must respect business definitions, permissions, safety constraints, and reusable reporting workflows.

### 7.1 Comparison with Direct LLM-to-SQL

Table [[tab:8]] sets out the structural difference. Direct LLM-to-SQL systems ask the model to generate executable SQL from natural language. This can be flexible, but it leaves safety and semantic correctness dependent on model behavior. AEGIS changes the role of the model. The model extracts intent, while SQL is produced by a rule-based compiler over a semantic layer.

| Property | Direct LLM-to-SQL | AEGIS |
|----------|-------------------|-------|
| SQL generation | Model-generated | Template-compiled |
| Schema exposure to LLM | Usually required | Limited to approved metric and dimension names (Section 4.4) |
| Business definitions | Inferred from schema/context | Declared in semantic layer |
| Unsupported requests | May still produce SQL | Clarify or reject |
| Safety control | Prompting and validation | Structural constraint plus validation |
| Output | Query/result | Saved dashboard widget |

This difference explains the main trade-off. AEGIS gives up unlimited query flexibility in exchange for stronger control over what can be asked, how it is translated, and what is allowed to execute.

### 7.2 Role of the Semantic Layer

The semantic layer is not only a convenience for matching words to columns. It is the boundary of the system's analytical knowledge. If a metric, dimension, or predicate is declared, users can ask for it in many natural phrasings and combine it with other supported concepts. If it is not declared, AEGIS should not invent an answer.

This design is especially important for business reporting because database column names rarely capture the full business meaning of a report. For example, revenue may need to exclude deleted orders, product-level revenue may need item-grain aggregation, and customer reports may require a specific customer identity field. These definitions belong in the semantic layer rather than in ad hoc SQL generated per request.

### 7.3 Refusal as a Correct System Behavior

A central result of this work is that refusal must be measured, not hidden. In a bounded analytics system, some user questions are outside the implemented semantic layer even if they are reasonable business questions. The 500-question benchmark therefore includes realistic e-commerce boundary requests, and AEGIS is evaluated on whether it rejects or clarifies them.

This is different from treating every non-answer as a failure. For AEGIS, answering an unsupported question with a plausible but wrong query is worse than declining it. The explicit ANSWER / CLARIFY / REJECT outcome model is therefore part of the architecture, not only an error-handling feature.

### 7.4 Generality of the Architecture

The prototype is implemented and evaluated primarily on nopCommerce with MySQL, but the architecture is not tied to that particular schema. To apply AEGIS to another system, the developer must define the semantic layer for that system and, where the target introduces genuinely new result shapes or SQL dialects, extend the compiler templates. The architecture remains the same: language understanding is separated from approved query compilation.

Section 6.8 reports this cost empirically rather than by assertion. Carrying the pipeline to WooCommerce — an independently authored e-commerce platform with a different star schema — required one declarative semantic-layer module and a bounded generalization that removed nopCommerce-specific literals from the compiler, with no change to the intent parser, the safety monitor, or the ANSWER / CLARIFY / REJECT outcome model, and with the nopCommerce path's emitted SQL unchanged. The ported pipeline then answered and matched every supported question in its evaluation set and refused every boundary one. The generality is thus demonstrated on a second schema at a measured, declaration-and-template cost, not only argued from the design.

## 8. Limitations and Future Work

AEGIS is intentionally bounded. Its safety and auditability come from the fact that all answerable concepts must be declared in the semantic layer and all executable SQL must be produced by rule-based compiler templates. The limitations below should therefore be read as explicit boundaries of the current nopCommerce implementation, not as reasons to bypass the architecture with free-form SQL generation.

- **Evaluation concentrated on e-commerce schemas.** The architecture has now been evaluated on two independently authored schemas — nopCommerce and WooCommerce (Section 6.8) — which demonstrates that it ports across different storage designs at a bounded, declarative cost. Both are e-commerce platforms, so cross-*domain* generality beyond commerce remains open: future work should repeat the same static-dataset process on a non-commerce operational database, where the semantic-layer vocabulary and the reportable-entity conventions differ more sharply than between two storefronts.
- **Author-generated natural-language data.** The 500-question dataset is static and checkable, but it is still author-generated. A stronger study would collect questions from store owners or administrators, then annotate answerability and expected semantic bindings with at least two independent annotators.
- **Finite semantic coverage.** Boundary questions about web telemetry, marketing attribution, support tickets, review-text sentiment, forecasting, churn prediction, supplier performance, fraud scoring, delivery SLA analysis, and product affinity are deliberately outside the current semantic layer. Supporting them requires adding approved metrics, dimensions, predicates, tables, and templates.
- **Report accuracy gap.** Fifteen of nopCommerce's twenty standard admin reports match the platform's own result set exactly. The other five did not match exactly: four differ only in presentation — row count, because the platform's reports carry their own limits, or label column — and the fifth, low stock, produced no query to compare. Closing the presentation gap by adding per-report presets would defeat the purpose of the semantic layer.
- **Correctness at scale.** Value-level verification covers the twenty reports, not all 425 supported questions; for those the evidence is that the compiled SQL resolves and executes. Extending value-level checking to a stratified sample of the dataset is the most useful next measurement.
- **Model pinning.** The gateway used for intent extraction resolved a routing alias per request, so the reported run spans two models. Each result row records the model that served it, but a single-model run is needed before parser-dependent figures can be attributed to one system.
- **LLM dependence for intent extraction.** The compiler and safety layer are rule-based, but natural-language intent extraction still depends on the configured LLM API. The live 500-question benchmark records parser success and exact intent agreement, but future work should compare multiple OpenAI-compatible models on the same static dataset.
- **Intent misinterpretation boundary.** AEGIS does not claim to perfectly infer intent from vague language. If the LLM converts an unsupported request into a plausible supported intent, rule-based validation may accept the standardized intent because it is now in the semantic-layer vocabulary. This is a prototype intent-extraction limitation, not a licence for free-form SQL: the executed query still comes only from approved semantic definitions.
- **Prototype database target.** The evaluated prototype targets nopCommerce on MySQL. This is an implementation and evaluation-scope choice, not an architectural limitation: the same semantic-layer and rule-based compilation design can support PostgreSQL, SQL Server, or other databases by adding dialect-specific compiler templates and safety rules.
- **Widget persistence.** The prototype stores widget metadata in simple local persistence. A production deployment should move the widget registry to a transactional database with migrations, ownership policies, and administrative audit views.

## 9. Conclusion

AEGIS is a system for turning plain-English reporting requests into dynamic, refreshable dashboard widgets over relational databases. Its contribution has three parts.

The first is architectural. The LLM is confined to understanding the question; query construction, chart selection, and widget storage are performed by fixed templates and rules downstream of it. Because the compiler emits SQL only by expanding a closed set of templates over a curated semantic layer, and never by inserting model-produced text, unsafe SQL is excluded by design rather than filtered after the fact (Section 4.7), under the assumptions stated in Section 8. The design thus shifts safety from a property the model must get right on each request to one the pipeline enforces structurally.

The second is a pair of mechanisms for the boundary of that vocabulary. Vocabulary injection removes the manually maintained synonym list and lets the model translate flexible user wording into structured semantic-layer intent. AEGIS then validates that structured intent before compilation, while retaining the original text only for narrow non-executable safety/scope cues. The ANSWER / CLARIFY / REJECT channel gives the pipeline somewhere to put the answer "this cannot be expressed here" when the structured intent is unsupported, ambiguous, destructive, sensitive, or outside the SQL-only analytical mode.

The third is evaluative. The final evaluation rests on two static nopCommerce evaluation materials rather than unsupported headline claims: a 500-question natural-language benchmark and nopCommerce's own twenty standard admin reports. On the live 500-question run, AEGIS answered 421 of 425 supported requests, executed 421, and declined all 75 of 75 realistic boundary requests. Against the platform's own report implementations, fifteen of twenty result sets matched exactly; of the remaining five, four differed only in presentation — row count or label column — and one was a request the model mapped to no approved metric. A direct LLM-to-SQL baseline without a semantic layer answered a third of the unanswerable questions anyway and produced three queries containing constructs the compiler forbids, which is the contrast the architecture is meant to produce.

AEGIS is therefore not an infinite natural-language-to-SQL engine. It is a bounded architecture for safe natural-language analytics over an approved semantic layer, suited to environments where data privacy, consistent reporting definitions, auditability, and reusable reporting widgets matter more than unlimited query flexibility.

## Appendix A: Intent-Extraction Prompt

The language model receives a single system prompt that is built at runtime from the semantic layer. The approved metric IDs, dimension IDs, and named-condition IDs, each with a short description, are pasted into the prompt, so the model maps the user's wording onto identifiers the rest of the pipeline already understands. This is the vocabulary-injection step of Section 4.4. The model is asked to return one typed JSON object and nothing else; it never writes SQL.

The object the model must return is given in Table [[tab:9]].

| Field | Type | Meaning |
|---|---|---|
| `intent_class` | string | analytical pattern: kpi, ranking, trend, comparison, exception, summary, segment, funnel, cohort, correlate, or tabular |
| `metric_term` | string or null | one approved metric ID, or null when none is named |
| `metric_terms` | string list | approved metric IDs for a multi-measure summary; empty otherwise |
| `dimension_term` | string or null | one approved dimension ID, or null |
| `filters` | object list | each a field, operator, and value over approved predicates |
| `sort` | asc, desc, or null | ranking direction |
| `limit` | integer or null | row cap for a ranking or listing |
| `time_term` | string or null | a time window only, never a grouping granularity |
| `confidence` | high, medium, or low | the model's own certainty |
| `needs_clarification` | boolean | true when the request cannot be answered as given |
| `clarification_reason` | string or null | why clarification is needed |
| `unmapped_terms` | string list | user words this vocabulary cannot express |

The prompt then states the rules the model must follow. The load-bearing ones are:

1. Return only raw JSON, use the approved IDs exactly, and never generate SQL.
2. Report confidence honestly: high only when every content word maps to an approved metric, dimension, filter value, or time expression; low whenever the mapping is a guess.
3. List in unmapped_terms only the domain concepts the vocabulary has no binding for, such as "support tickets", "sentiment", or "page load time", quoted in the user's own words. Do not list time expressions, aggregation words, or ordinary verbs, which other stages handle.
4. When the request needs data the vocabulary does not model, still return valid JSON, but set confidence to low, needs_clarification to true, and record the offending words. Do not substitute the nearest approved ID to force an answer: a near-miss substitution produces a confident wrong answer, which is worse than no answer.
5. The system is read-only, so a request to change, delete, refund, email, or export anything is not mapped to a query but sent back for clarification.

These rules are what turn a model-reported gap into the ANSWER / CLARIFY / REJECT decision of Section 4.9.

## Appendix B: Semantic-Layer Format

Every answerable concept is declared as a typed object in the semantic layer. The three main object types and their fields are listed in Table [[tab:10]]. A metric or dimension names the one SQL expression it stands for and the table that expression reads from; join paths are declared once and reused, so the compiler never infers a join.

| Object | Field | Purpose |
|---|---|---|
| Metric | id, label, description | identifier, display name, and human description |
| Metric | sql_expr | the aggregate expression, such as a SUM or COUNT |
| Metric | binding_table, required_joins | the primary table it reads and any extra tables to join |
| Metric | item_grain_equivalent | the item-level counterpart to use when a breakdown is finer than the order the metric sums over, so a total is not multiplied across a join |
| Metric | time_anchor | the date column a time window is applied to |
| Dimension | id, label, sql_expr, binding_table | identifier, name, the column, and its table |
| Dimension | group_expr | the expression to group by when the displayed value is not unique, since two customers may share a name |
| Dimension | is_label | marks the one attribute that identifies the entity |
| JoinPath | source, target, on_clause | an approved join between two tables |

Two kinds of predicate are also declared centrally. Mandatory predicates are applied whenever their table is in the join path, regardless of the request: the soft-delete filters (`o.Deleted = 0`, `p.Deleted = 0`, `cu.Deleted = 0`) that nopCommerce's own reports apply before aggregating. Named conditions are approved filters a user can ask for by meaning rather than by threshold, such as `low_stock` and `incomplete_order`; their definition is fixed by the deployment and is not the user's to supply.

## Appendix C: Approved Metric Definitions

Table [[tab:11]] lists the approved metrics and the SQL expression each one compiles to, read directly from the semantic-layer source.

| Metric ID | Label | SQL expression |
|---|---|---|
| `revenue` | Total Revenue | `SUM(COALESCE(o.OrderTotal, 0))` |
| `net_revenue` | Net Revenue | `SUM(COALESCE(o.OrderTotal, 0) - COALESCE(o.RefundedAmount, 0))` |
| `order_count` | Number of Orders | `COUNT(DISTINCT o.Id)` |
| `avg_order_value` | Average Order Value | `AVG(COALESCE(o.OrderTotal, 0))` |
| `item_quantity` | Quantity Sold | `SUM(COALESCE(oi.Quantity, 0))` |
| `shipping_cost` | Shipping Cost | `SUM(o.OrderShippingExclTax)` |
| `customer_count` | Number of Customers | `COUNT(DISTINCT cu.Id)` |
| `refund_count` | Number of Refunds | `COUNT(DISTINCT CASE WHEN o.RefundedAmount > 0 THEN o.Id END)` |
| `refund_amount` | Total Refunded | `SUM(o.RefundedAmount)` |
| `discount_amount` | Total Discount | `SUM(o.OrderDiscount)` |
| `profit` | Profit | `SUM(COALESCE(o.OrderTotal, 0) - COALESCE(o.OrderSubtotalExclTax, 0))` |
| `line_item_revenue` | Product Revenue | `SUM(oi.PriceExclTax)` |
| `tax_amount` | Tax Amount | `SUM(o.OrderTax)` |
| `line_item_cost` | Product Cost | `SUM(COALESCE(oi.OriginalProductCost, 0) * COALESCE(oi.Quantity, 0))` |
| `line_item_discount` | Line Item Discount | `SUM(oi.DiscountAmountExclTax)` |
| `shipment_count` | Shipment Count | `COUNT(DISTINCT sh.Id)` |
| `coupon_redemption_count` | Coupon Redemptions | `COUNT(DISTINCT duh.Id)` |
| `cart_item_count` | Cart Items | `COUNT(DISTINCT sci.Id)` |
| `review_count` | Number of Reviews | `COUNT(DISTINCT pr.Id)` |
| `avg_review_rating` | Average Review Rating | `AVG(pr.Rating)` |
| `search_term_count` | Search Term Count | `COUNT(*)` |

Six further metrics are defined as ratios of these base measures rather than as a direct expression: profit margin, refund rate, discount rate, product profit, product profit margin, and product discount rate.

---

## References

Affolter, K., Stockinger, K., & Bernstein, A. (2019). A comparative survey of recent natural language interfaces for databases. *The VLDB Journal*, *28*, 793-819.

Blunschi, L., Jossen, C., Kossmann, D., Mori, M., & Stockinger, K. (2012). SODA: Generating SQL for business users. *Proceedings of the VLDB Endowment*, *5*(10), 932-943.

Deng, D., Wu, A., Qu, H., & Wu, Y. (2023). DashBot: Insight-driven dashboard generation based on deep reinforcement learning. *IEEE Transactions on Visualization and Computer Graphics*, *29*(1), 690-700.

Gao, D., Wang, H., Li, Y., Sun, X., Qian, Y., Ding, B., & Zhou, J. (2024). Text-to-SQL empowered by large language models: A benchmark evaluation. *Proceedings of the VLDB Endowment*, *17*(5), 1132-1145.

Gao, T., Dontcheva, M., Adar, E., Liu, Z., & Karahalios, K. G. (2015). DataTone: Managing ambiguity in natural language interfaces for data visualization. In *Proceedings of the 28th Annual ACM Symposium on User Interface Software and Technology (UIST)* (pp. 489-500).

Lee, G., Hwang, H., Bae, S., Kwon, Y., Shin, W., Yang, S., Seo, M., Kim, J.-Y., & Choi, E. (2022). EHRSQL: A practical text-to-SQL benchmark for electronic health records. In *Advances in Neural Information Processing Systems: Datasets and Benchmarks Track* (Vol. 35).

Lehmann, C., Gehrig, D., Holdener, S., Saladin, C., Monteiro, J. P., & Stockinger, K. (2022). Building natural language interfaces for databases in practice. In *Proceedings of the 34th International Conference on Scientific and Statistical Database Management (SSDBM)* (Article 20).

Lei, F., et al. (2025). Spider 2.0: Evaluating language models on real-world enterprise text-to-SQL workflows. In *Proceedings of the International Conference on Learning Representations (ICLR)*.

Li, F., & Jagadish, H. V. (2014). Constructing an interactive natural language interface for relational databases. *Proceedings of the VLDB Endowment*, *8*(1), 73-84.

Li, J., Hui, B., Qu, G., Yang, J., Li, B., Li, B., Wang, B., Qin, B., Geng, R., Huo, N., Zhou, X., Ma, C., Li, G., Chang, K. C.-C., Huang, F., Cheng, R., & Li, Y. (2023). Can large language models serve as a database interface? A big bench for large-scale database grounded text-to-SQLs. In *Advances in Neural Information Processing Systems*, *36*.

Liu, M., Li, J., Wang, T., Yang, S., & Liu, X. (2026). A systematic review of natural language interfaces for databases. *Frontiers of Computer Science*, *20*, 2011623.

Luo, Y., Tang, N., Li, G., Tang, J., Chai, C., & Qin, X. (2021). Synthesizing natural language to visualization (NL2VIS) benchmarks from NL2SQL benchmarks. In *Proceedings of the ACM SIGMOD International Conference on Management of Data* (pp. 1235-1247).

Narechania, A., Srinivasan, A., & Stasko, J. (2021). nl4dv: A toolkit for generating analytic specifications for data visualization from natural language queries. *IEEE Transactions on Visualization and Computer Graphics*, *27*(2), 369-379.

OpenAI. (2024). *Introducing structured outputs in the API*.

Pedro, R., Castro, D., Carreira, P., & Santos, N. (2025). Prompt-to-SQL injections. In *Proceedings of the IEEE/ACM 47th International Conference on Software Engineering (ICSE)*.

Pourreza, M., & Rafiei, D. (2023). DIN-SQL: Decomposed in-context learning of text-to-SQL with self-correction. *Advances in Neural Information Processing Systems*, *36*, 28448-28472.

Saha, D., Floratou, A., Sankaranarayanan, K., Minhas, U. F., Mittal, A. R., & Özcan, F. (2016). ATHENA: An ontology-driven system for natural language querying over relational data stores. *Proceedings of the VLDB Endowment*, *9*(12), 1209-1220.

Scholak, T., Schucher, N., & Bahdanau, D. (2021). PICARD: Parsing incrementally for constrained auto-regressive decoding from language models. In *Proceedings of the 2021 Conference on Empirical Methods in Natural Language Processing (EMNLP)* (pp. 9895-9901).

Setlur, V., Battersby, S. E., Tory, M., Gossweiler, R., & Chang, A. X. (2016). Eviza: A natural language interface for visual analysis. In *Proceedings of the 29th Annual ACM Symposium on User Interface Software and Technology (UIST)* (pp. 365-377).

Shailesh, G. N., Prateek, M., Vishal, S., & Shivananda, P. (2025). Conversational BI: Natural language interface to business dashboards. *International Journal of Engineering Research & Technology*, *14*(12).

Shalaan, H. S., Hammad, M., El-Attar, N. E., & Elgendy, N. (2025). G-SQL: A schema-aware and rule-guided approach for natural language to SQL. *IEEE Access*, *13*, 158520-158534.

Shi, D., Xu, X., Sun, F., Shi, Y., & Cao, N. (2021). Calliope: Automatic visual data story generation from a spreadsheet. *IEEE Transactions on Visualization and Computer Graphics*, *27*(2), 464-474.

Su, X., Zhang, Y., Wang, X., Li, Y., & Liu, H. (2026). A robust natural language text-to-SQL generation framework. *Scientific Reports*, *16*, Article 7892.

Talaei, S., et al. (2024). CHESS: Contextual harnessing for efficient SQL synthesis. *arXiv:2405.16755*.

Wang, B., Shin, R., Liu, X., Polozov, O., & Richardson, M. (2020). RAT-SQL: Relation-aware schema encoding and linking for text-to-SQL parsers. In *Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics (ACL)* (pp. 7567-7578).

Wang, B., et al. (2025). MAC-SQL: A multi-agent collaborative framework for text-to-SQL. In *Proceedings of the 31st International Conference on Computational Linguistics (COLING)* (pp. 540-557).

Wang, Y., Sun, Z., Zhang, H., Cui, W., Xu, K., Ma, X., & Zhang, D. (2020). DataShot: Automatic generation of fact sheets from tabular data. *IEEE Transactions on Visualization and Computer Graphics*, *26*(1), 895-905.

Wu, A., Wang, Y., Zhou, M., He, X., & Qu, H. (2022). MultiVision: Designing analytical dashboards with deep learning based recommendation. *IEEE Transactions on Visualization and Computer Graphics*, *28*(1), 162-172.

Yu, T., Li, Z., Zhang, Z., Zhang, R., & Radev, D. (2018). Spider: A large-scale human-labeled dataset for complex and cross-domain semantic parsing and text-to-SQL task. In *Proceedings of the 2018 Conference on Empirical Methods in Natural Language Processing (EMNLP)* (pp. 3911-3921).

Yu, T., Zhang, R., Yang, K., Yasunaga, M., Wang, D., Li, Z., Ma, J., Li, I., Yao, Q., Roman, S., Zhang, Z., & Radev, D. (2019a). SParC: Cross-domain semantic parsing in context. In *Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics (ACL)* (pp. 4511-4523).

Yu, T., Zhang, R., Er, H., Li, S., Xue, E., Pang, B., Lin, X. V., Tan, Y. C., Shi, T., Li, Z., Jiang, Y., Yasunaga, M., Shim, S., Chen, T., Fabbri, A. R., Li, Z., Chen, L., Zhang, Y., Dixit, S., ... Radev, D. (2019b). CoSQL: A conversational text-to-SQL challenge towards cross-domain natural language interfaces to databases. In *Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing (EMNLP)* (pp. 1962-1979).

Zhang, Y., Dong, X., Chang, S., Yu, T., Shi, P., & Zhang, R. (2020). Did you ask a good question? A cross-domain question intention classification benchmark for text-to-SQL. *arXiv:2010.12634*.

Zhong, V., Xiong, C., & Socher, R. (2018). Seq2SQL: Generating structured queries from natural language using reinforcement learning. In *Proceedings of the International Conference on Learning Representations (ICLR)*.
