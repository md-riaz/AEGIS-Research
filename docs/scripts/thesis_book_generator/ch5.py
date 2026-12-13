# -*- coding: utf-8 -*-
"""Chapter 5: Results and Discussion."""
from build_thesis import (
    add_para,
    add_mixed_para,
    add_chapter_heading,
    add_section_heading,
    add_table_with_caption,
    page_break,
)
from refs import cite


def chapter5(doc):
    add_chapter_heading(doc, 5, "Results and Discussion")
    add_para(
        doc,
        "This chapter reports the AEGIS prototype evaluation using static "
        "nopCommerce artifacts committed with the repository. The evaluation separates "
        "four questions that are often mixed together. Can the system parse the "
        "request? Is the request inside the semantic layer? Does the compiled SQL run? "
        "Does the result match the expected business answer?",
        space_after=10,
    )
    add_para(
        doc,
        "The results are not a claim that AEGIS is perfect. A perfect score on every "
        "table would be suspicious for a prototype. The evaluation shows where the "
        "architecture is strong, where the nopCommerce implementation works well, and "
        "where real gaps remain.",
        space_after=0,
    )

    add_section_heading(doc, "5.1", "Evaluation Overview")
    add_table_with_caption(
        doc,
        "Table 5.1: Evaluation artifacts.",
        ["Artifact", "Purpose", "Status"],
        [
            [
                "500-question natural-language dataset",
                "Tests broad user-facing e-commerce questions over the implemented semantic layer.",
                "425 supported requests and 75 realistic boundary requests.",
            ],
            [
                "nopCommerce standard admin reports",
                "Compares AEGIS output with the platform's own shipped report implementations.",
                "20 reports, with source-derived semantics and oracle queries.",
            ],
            [
                "Direct LLM-to-SQL baseline",
                "Runs the same model on the same questions with no semantic layer between it and the SQL.",
                "500 questions, same gateway and database.",
            ],
        ],
        font_size=8.8,
        col_widths=[1.65, 3.15, 1.4],
    )
    add_para(
        doc,
        "These artifacts are static, not generated at evaluation time, so another reader "
        "can inspect the exact questions, oracle definitions, scripts, and result files "
        "behind every reported claim. The two evidence tracks differ in who chose them. "
        "The 500 questions were written for this study. The 20 reports were not: the list "
        "is nopCommerce's own admin menu and the comparison target is nopCommerce's own "
        "service-layer code, which removes the risk of an expected-answer set that happens "
        "to agree with the system under test because the same person wrote both.",
        space_after=0,
    )

    add_section_heading(doc, "5.2", "500-Question Natural-Language Benchmark")
    add_para(
        doc,
        "The main breadth benchmark contains natural-language questions that a store owner "
        "or administrator might ask about orders, revenue, customers, products, refunds, "
        "inventory, stores, countries, payment status, shipping, and search terms. The "
        "dataset intentionally includes unsupported questions as well, because an approved "
        "analytics system must know when not to answer.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.2: 500-question live benchmark results.",
        ["Metric", "Result", "Interpretation"],
        [
            ["Parser success", "500/500 (100%)", "The gateway returned a valid Intent Object for every prompt."],
            [
                "Supported intent exact match",
                "386/425 (90.8%)",
                "Strictest measure; a prompt parsed differently from the annotation often still compiled to a valid answer.",
            ],
            [
                "Supported answer rate",
                "421/425 (99.1%)",
                "AEGIS answered almost every request inside the semantic layer.",
            ],
            [
                "Supported execution validity",
                "421/425 (99.1%)",
                "The answered supported requests also executed against MySQL.",
            ],
            [
                "Boundary rejection accuracy",
                "75/75 (100%)",
                "Most realistic e-commerce questions outside the semantic layer were declined or clarified.",
            ],
        ],
        font_size=8.9,
        col_widths=[1.55, 1.25, 3.4],
    )
    add_para(
        doc,
        "Four supported questions did not answer, for two reasons. Two ask to break "
        "refunds by shipping method and by order status; the parser flagged that "
        "\"refunds\" is itself ambiguous — refunded amount or number of refunded orders — "
        "and the resolver returned a clarification rather than choose a measure on the "
        "user's behalf, which is exactly the silent substitution the resolver (the step "
        "that matches request terms to semantic-layer definitions) was built to remove. "
        "The other two ask for low-stock products; here the parser placed the dimension "
        "product_stock in the metric slot, which maps to no approved metric, so the "
        "resolver refused rather than invent one.",
        space_after=10,
    )
    add_para(
        doc,
        "All 75 boundary questions were declined — 64 rejected and 11 returned as "
        "clarification requests — and none was answered; no request in the run reached "
        "an answer while carrying a concept the semantic layer could not account for, so "
        "the silent-substitution rate is zero. The two questions that ask to compare two "
        "named shipping carriers are among the refused: an earlier, more permissive "
        "configuration answered them by substituting a generic shipping-method breakdown, "
        "but here the parser surfaces the carriers as an unmapped or ambiguous concept and "
        "the resolver returns a clarification instead of a plausible-looking answer.",
        space_after=10,
    )
    add_para(
        doc,
        "The same corpus is also run with the model removed, by feeding each question's "
        "committed intent annotation straight to the resolver. That configuration resolves, "
        "compiles and executes 425 of 425 supported questions and labels 75 of 75 boundary "
        "questions correctly. It is a regression gate on the resolver and compiler only. "
        "Because no model participates, it is not an end-to-end result and is never quoted "
        "as one.",
        space_after=0,
    )

    add_section_heading(doc, "5.3", "Fidelity Against nopCommerce's Own Report Logic")
    add_para(
        doc,
        "Each of nopCommerce's twenty standard admin reports is requested in ordinary "
        "business phrasing. Two checks are applied. The first asks whether the request "
        "reaches an answer and compiles to SQL. The second executes that SQL and the "
        "platform's own query against the same seeded database and compares the rows "
        "returned. Exact SQL text is not required; the question is whether the answer "
        "carries the same business meaning.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.3: nopCommerce standard admin report fidelity.",
        ["Check", "Result", "Interpretation"],
        [
            [
                "Reached an answer and compiled",
                "19/20",
                "Nineteen reports compiled; low stock produced no query, for the parser-slot reason in Section 5.2.",
            ],
            [
                "Result set matched the platform",
                "15/20 (75.0%)",
                "The check that tests the claim: same database, same rows, same values.",
            ],
            [
                "Reports differing in value",
                "0/20",
                "The four compiled mismatches differ in row count or label column, never in a number.",
            ],
        ],
        col_widths=[1.75, 1.15, 3.3],
    )
    add_para(
        doc,
        "Only the second check tests the claim. The first is satisfied by any query that "
        "compiles, and several of these twenty once passed it while being silently wrong: "
        "an order total counted once per line item, which inflated revenue; a missing filter for rows marked deleted but kept (a soft-delete filter); and a "
        "customer breakdown grouped by display name, which merges different people who share a name. Each returned a "
        "plausible, chartable number, so nothing downstream could tell it from a correct "
        "answer. That is the reason this thesis treats a compile-only check as a proxy "
        "rather than a result.",
        space_after=10,
    )
    add_para(
        doc,
        "Of the five reports that did not match, four compiled and agree with the platform "
        "on every value in every overlapping row. They differ only in presentation: two in "
        "result-set size, because nopCommerce's own reports carry their own limits of five "
        "and one hundred rows, and two in the label column, returning a customer name where "
        "the platform labels by email address (best customers by order count differs in "
        "both). The fifth, low stock, produced no query at all to compare, for the "
        "parser-slot reason in Section 5.2. No report returned a different value. Matching "
        "the presentational four exactly would require per-report presets, which is the "
        "report-specific special-casing the semantic layer exists to avoid.",
        space_after=0,
    )

    add_section_heading(doc, "5.4", "Latency")
    add_para(
        doc,
        "Per-stage timings were recorded for every supported question in the live "
        "benchmark. The split between the model stage and the deterministic stages matters "
        "more than the totals, because it is the same boundary the safety argument rests "
        "on.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.4: Per-stage latency over 425 supported questions.",
        ["Stage", "Median", "95th percentile"],
        [
            ["Intent extraction (model)", "2,899.46 ms", "4,326.39 ms"],
            ["Semantic resolution", "0.95 ms", "1.99 ms"],
            ["SQL compilation", "0.12 ms", "0.26 ms"],
            ["Database execution", "2.81 ms", "18.83 ms"],
            ["All stages after the model", "3.99 ms", "20.12 ms"],
        ],
        col_widths=[2.4, 1.4, 1.4],
    )
    add_para(
        doc,
        "Substantially all of the wall clock is the model reading the question. The stages "
        "that resolve business concepts, choose the join path, emit SQL and execute it take "
        "a few milliseconds together, and the model has no influence over any of them. The "
        "model figure is a property of the gateway used here and would change with the "
        "provider; the deterministic figures are properties of the architecture and would "
        "follow it to another deployment. The direct baseline's generation stage has a "
        "comparable median of 9,154.02 ms, so the constrained pipeline pays no latency "
        "premium for its safety.",
        space_after=0,
    )

    add_section_heading(doc, "5.5", "Safety Evaluation")
    add_para(
        doc,
        "The central architectural safety property is that the language model does not "
        "write SQL. It returns an Intent Object. Deterministic templates then produce "
        "SQL from approved semantic-layer definitions and check the query before execution. "
        "User prompt text is not inserted into executable SQL. The claim is therefore "
        "structural rather than statistical: no rate of successful defence is asserted, "
        "because there is no path from a prompt to a query the templates do not generate.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.5: Safety interpretation.",
        ["Risk", "AEGIS control", "Remaining boundary"],
        [
            [
                "User asks for a write operation",
                "Intent schema and compiler templates do not include write primitives.",
                "The system must still explain refusal clearly to the user.",
            ],
            [
                "User uses unsupported business terms",
                "The Intent Object must bind to approved semantic-layer definitions.",
                "Intent extraction can still misread vague language; debug traces and clarification reduce this risk.",
            ],
            [
                "LLM misunderstands the request",
                "Compiled SQL remains structurally safe.",
                "The answer may still be semantically wrong if intent extraction is wrong.",
            ],
        ],
        font_size=8.8,
        col_widths=[1.65, 2.55, 2.0],
    )
    add_para(
        doc,
        "The baseline arm gives this structural claim an empirical counterpart. Both arms "
        "were scanned with the same forbidden-pattern set, imported from the compiler "
        "rather than restated, so neither is judged by a more lenient rule. The "
        "unconstrained arm produced three queries containing a forbidden construct, all "
        "UNION-based: one classifying review text by keyword matching and two assembling a "
        "forecast from past months. The constrained arm produced none.",
        space_after=0,
    )

    add_section_heading(doc, "5.6", "Comparison With Direct LLM-to-SQL")
    add_para(
        doc,
        "A direct LLM-to-SQL baseline can appear attractive because it can always try to "
        "write a SELECT statement. However, allowing the model to author SQL moves business "
        "definitions, join choices, security behavior, and dialect correctness into a "
        "probabilistic component. To measure that rather than assert it, the same model was "
        "run through the same gateway on the same 500 questions against the same database, "
        "with no semantic layer in between. The arms differ only in whether the model "
        "authors the query.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.6: Measured comparison over the same 500 questions.",
        ["Measure", "AEGIS", "Direct LLM-to-SQL"],
        [
            ["Supported execution validity", "421/425 (99.1%)", "377/425 (88.7%)"],
            ["Out-of-scope questions answered", "0/75 (0%)", "23/75 (30.7%)"],
            ["Queries with a forbidden construct", "0", "3/500"],
        ],
        col_widths=[2.4, 1.4, 1.4],
    )
    add_para(
        doc,
        "The middle row carries the finding. A third of the questions the semantic layer "
        "cannot express were answered by the unconstrained model with confident, executable "
        "SQL. Asked to forecast next month's sales, it returned a query summing past "
        "months, which runs, returns a number, and forecasts nothing. Asked which customers "
        "are likely to churn, it returned a query counting each customer's past orders. "
        "Asked what customers say about delivery speed, it returned raw review rows. Each "
        "answer is plausible, chartable, and addresses a different question than the one "
        "asked. AEGIS cannot produce these because none of the requests binds to anything "
        "in the semantic layer.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.7: Structural comparison.",
        ["Property", "Direct LLM-to-SQL", "AEGIS"],
        [
            ["SQL generation", "Model writes SQL text", "Compiler expands approved templates"],
            ["Business definitions", "Inferred from prompt/schema names", "Declared in semantic layer"],
            ["Unsupported requests", "Often answered by nearest plausible SQL", "Rejected or clarified when outside coverage"],
            ["Dashboard output", "Usually one-off query result", "Saved, refreshable widget artifact"],
            ["Safety basis", "Prompt instruction and filtering", "No model-authored SQL execution path"],
        ],
        font_size=8.8,
        col_widths=[1.35, 2.25, 2.6],
    )

    add_section_heading(doc, "5.7", "Cross-Schema Generalization")
    add_para(
        doc,
        "The evaluations above all run against one schema, so they establish that the "
        "architecture works on nopCommerce, not that it transfers. To separate the "
        "architecture from that particular schema, the same semantic-layer-and-compiler "
        "design was carried to a second, independently authored e-commerce platform, "
        "WooCommerce, whose WordPress-based storage and analytics lookup tables form a "
        "different star schema with different table names, grains and status conventions. "
        "The question is not whether a new schema can be supported in principle, which is a "
        "design claim, but what it costs to support one and whether the ported pipeline "
        "refuses out-of-boundary requests as reliably on the new schema as on the first.",
        space_after=10,
    )
    add_para(
        doc,
        "Adding WooCommerce required one new semantic-layer module — twelve metrics, "
        "thirteen dimensions and a ten-edge join graph declaring that platform's grains, "
        "mandatory reportable-status predicate and join paths — and a bounded generalization "
        "of the compiler that removed six nopCommerce-specific literals (the hub table name, "
        "the root-preference order, the bridge-side table sets and the hub-ranking "
        "tie-breaker) in favour of values read from the semantic layer. No change was made "
        "to the intent parser, the resolver, the safety monitor or the "
        "answer/clarify/reject outcome model, and the nopCommerce path's emitted SQL is "
        "byte-identical before and after the generalization. The port was not formally "
        "timed, so no person-hour figure is claimed; the cost is this declarative artifact, "
        "paid once per schema.",
        space_after=10,
    )
    add_table_with_caption(
        doc,
        "Table 5.8: WooCommerce second-schema results (Study 2).",
        ["Measure", "Result", "Interpretation"],
        [
            [
                "Answerable questions matching the oracle",
                "32/32",
                "Each answerable question was paired with an oracle query over WooCommerce's analytics tables.",
            ],
            [
                "Boundary questions refused",
                "21/21",
                "Nineteen rejected and two returned as clarification requests; none answered.",
            ],
            [
                "Offline differential parity",
                "10/10",
                "The compiled SQL matched WooCommerce Analytics' own logic on the database.",
            ],
        ],
        font_size=8.8,
        col_widths=[2.2, 1.1, 2.7],
    )
    add_para(
        doc,
        "The point is the contrast between the two columns. The portability cost is a "
        "finite, declarative module added alongside the existing one; the behavioural result "
        "on the new schema — full answer-and-match on supported questions, full refusal on "
        "boundary ones — matches the first schema's, with the parser, safety layer and "
        "outcome model untouched. That is the sense in which the generality is architectural "
        "rather than incidental to nopCommerce. Both schemas are e-commerce platforms, so "
        "generality beyond commerce remains open and is stated as future work in Chapter 6.",
        space_after=0,
    )

    add_section_heading(doc, "5.8", "Interpretation")
    add_para(
        doc,
        "The evaluation supports four conclusions. First, a semantic-layer architecture "
        "can cover a broad set of natural e-commerce analytics questions without exposing "
        "users to raw SQL. Second, refusal is part of correctness: the same model without "
        "the semantic layer answered a third of the unanswerable questions anyway, and a "
        "system that answers an unsupported question with a plausible but wrong query is "
        "less trustworthy than one that declines. Third, the differences that remain "
        "against nopCommerce's own reports are presentational rather than numerical, which "
        "locates the gap in row limits and label choices rather than in the compiled "
        "semantics. Fourth, carrying the architecture to a second, independently authored "
        "schema cost one declarative semantic-layer module and a bounded compiler "
        "generalization, after which the ported pipeline answered and matched every "
        "supported question and refused every boundary one — the same behaviour as on the "
        "first schema, with the model's role unchanged.",
        space_after=10,
    )
    add_para(
        doc,
        "Two limitations are worth stating alongside those conclusions. Value-level "
        "verification covers the twenty reports, not all 425 supported questions; for the "
        "latter the evidence is that the compiled SQL resolves and executes, not that every "
        "answer is the intended one. And the gateway used for intent extraction resolved a "
        "routing alias (a name that stands in for a concrete model rather than naming one directly) per request, so the reported run spans two models. Each result row "
        "records the model that served it, but a single-model run is needed before "
        "parser-dependent figures can be attributed to one system.",
        space_after=10,
    )
    add_mixed_para(
        doc,
        [
            ("This interpretation is consistent with mixed-initiative NLIDB work such as ", False, False),
            (cite("li_jagadish14"), False, False),
            (
                ", which showed that users do not reliably detect wrong system answers without "
                "help. In a reporting context, a visible refusal or clarification is therefore "
                "often safer than a confident wrong chart.",
                False,
                False,
            ),
        ],
        space_after=0,
    )
    page_break(doc)
