# -*- coding: utf-8 -*-
"""Chapters 6-7: Limitations and Future Work, Conclusion, and References."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from build_thesis import (
    add_para,
    add_chapter_heading,
    add_section_heading,
    add_bullet,
    set_hanging_indent,
    page_break,
    FONT,
)
from refs import REFS


def chapter6(doc):
    add_chapter_heading(doc, 6, "Limitations and Future Work")

    add_section_heading(doc, "6.1", "Limitations")
    add_para(
        doc,
        "AEGIS is intentionally bounded. Its safety and auditability come from the "
        "fact that all answerable concepts must be declared in the semantic layer "
        "and all executable SQL must be produced by deterministic compiler templates. "
        "The limitations below should therefore be read as explicit boundaries of "
        "the current nopCommerce prototype, not as reasons to bypass the architecture "
        "with free-form SQL generation.",
        space_after=10,
    )
    add_bullet(
        doc,
        "The final evaluation is over one e-commerce deployment, nopCommerce. The "
        "results show that the architecture works in this domain, but they do not "
        "prove cross-domain generality.",
        bold_lead="Single-domain evaluation: ",
    )
    add_bullet(
        doc,
        "The 500-question dataset is static and checkable, but it is still "
        "author-generated. A stronger study would collect questions from store "
        "owners or administrators and annotate them with at least two reviewers.",
        bold_lead="Author-generated natural-language data: ",
    )
    add_bullet(
        doc,
        "Boundary questions about web telemetry, marketing attribution, support "
        "tickets, review-text sentiment, forecasting, churn prediction, supplier "
        "performance, fraud scoring, delivery SLA analysis, and product affinity "
        "are deliberately outside the current semantic layer.",
        bold_lead="Finite semantic coverage: ",
    )
    add_bullet(
        doc,
        "Fifteen of the twenty nopCommerce admin reports reproduce the platform's own "
        "result set exactly. The five that do not agree with the platform on every "
        "value in every overlapping row and differ only in how many rows are returned "
        "and which column labels them. Closing that gap means per-report row limits and "
        "label presets, which is the report-specific special-casing the semantic-layer "
        "design exists to avoid.",
        bold_lead="Remaining Admin fidelity gap: ",
    )
    add_bullet(
        doc,
        "The seeded catalogue is small relative to the order volume: 17 products across 8 "
        "categories, against 2,500 orders and 6,320 order lines. Order-side reports are "
        "therefore exercised on realistic volume, but the product and category reports are "
        "not: a bestsellers ranking over 17 products and a revenue breakdown over 8 "
        "categories are short lists, so four of the twenty differentials agree with the "
        "platform on a narrow result set. The compiled SQL is the same either way, but a "
        "wider catalogue would test it harder.",
        bold_lead="Catalogue scale in the seeded database: ",
    )
    add_bullet(
        doc,
        "Value-level correctness at scale rests on the twenty admin reports rather than "
        "on all 425 supported questions. For those 425 the evidence is that the compiled "
        "SQL resolves and executes, not that every returned value is the intended one. "
        "Extending value-level verification to a stratified sample of the corpus is the "
        "most useful next measurement.",
        bold_lead="Correctness evidence is narrower than coverage: ",
    )
    add_bullet(
        doc,
        "Substantially all end-to-end latency is the model reading the question; every "
        "deterministic stage after it completes in a few milliseconds. The model figure "
        "is a property of the gateway used here, so end-to-end response time would change "
        "with the provider even though the architecture's own cost would not.",
        bold_lead="Response time is dominated by the provider: ",
    )
    add_bullet(
        doc,
        "The compiler and safety layer are deterministic, but natural-language intent "
        "extraction still depends on the configured LLM API. Future work should compare "
        "multiple OpenAI-compatible models on the same static dataset.",
        bold_lead="LLM dependence for intent extraction: ",
    )
    add_bullet(
        doc,
        "The evaluated prototype targets nopCommerce on MySQL. This is an implementation "
        "and evaluation-scope choice, not an architectural limitation; other databases "
        "require dialect-specific compiler templates and safety rules.",
        bold_lead="Prototype database target: ",
    )
    add_bullet(
        doc,
        "The prototype stores widget metadata in simple local persistence. A production "
        "deployment should move the widget registry to a transactional database with "
        "migrations, ownership policies, and administrative audit views.",
        bold_lead="Widget persistence: ",
    )
    add_bullet(
        doc,
        "Stage 4 is demonstrated, not enforced, and none of the results in Chapter 5 "
        "exercise it. The shipped role predicates reference illustrative columns rather "
        "than columns of the evaluation schema, role values are interpolated into the "
        "predicate text instead of being bound as parameters, and the demonstration "
        "server calls the rewriter with a single unrestricted role. A deployment serving "
        "more than one role would need the predicates rewritten against its own schema, "
        "parameter binding for role values, a hard failure when a scope cannot be applied "
        "to the compiled join path, and database-level row security underneath the "
        "application layer.",
        bold_lead="Permission rewriting is not evaluated: ",
    )

    add_section_heading(doc, "6.2", "Future Work")
    add_bullet(
        doc,
        "Verify returned values, not just execution, on a stratified sample of the "
        "500-question corpus, so that value-level correctness rests on more than the "
        "twenty admin reports.",
        bold_lead="Value-level verification at scale: ",
    )
    add_bullet(
        doc,
        "Express row limits and label columns as general, requester-visible options "
        "rather than per-report presets, so that a request can match a platform report's "
        "presentation without the compiler learning that report's name.",
        bold_lead="General limit and label handling: ",
    )
    add_bullet(
        doc,
        "The architecture has now been evaluated on two independently authored schemas, "
        "nopCommerce and WooCommerce (Section 5.7), which ports across different storage "
        "designs at a bounded, declarative cost. Both are e-commerce platforms, so "
        "cross-domain generality remains open: repeat the static-dataset process on a "
        "non-commerce operational database, where the vocabulary and reportable-entity "
        "conventions differ more sharply than between two storefronts.",
        bold_lead="Cross-domain evaluation beyond e-commerce: ",
    )
    add_bullet(
        doc,
        "Build a guided interface so analysts can define metrics, dimensions, predicates, "
        "join paths, and display labels without editing Python code.",
        bold_lead="Semantic-layer tooling: ",
    )
    add_bullet(
        doc,
        "Collect real user questions and perform independent answerability and oracle "
        "annotation, including inter-annotator agreement.",
        bold_lead="Human dataset study: ",
    )
    add_bullet(
        doc,
        "Compare parser accuracy, refusal behavior, and execution validity across several "
        "OpenAI-compatible LLM APIs while keeping the compiler and semantic layer fixed.",
        bold_lead="Model comparison: ",
    )


def chapter7(doc):
    page_break(doc)
    add_chapter_heading(doc, 7, "Conclusion")
    add_para(
        doc,
        "This thesis presented AEGIS, a constraint-based architecture for safe "
        "LLM-assisted natural-language analytics over relational databases. The "
        "system limits the language model to intent extraction while query construction, "
        "chart selection, and widget persistence are handled by deterministic components. "
        "This design makes approved business terms explicit through a semantic layer and "
        "avoids exposing raw SQL generation authority to the language model.",
        space_after=12,
    )
    add_para(
        doc,
        "The final evaluation used static nopCommerce datasets rather than an ad hoc "
        "one-time question set. On the 500-question live benchmark, AEGIS parsed 500 "
        "of 500 prompts, answered 421 and executed 421 of 425 supported requests, and "
        "rejected or clarified all 75 realistic boundary requests. Against nopCommerce's "
        "twenty standard admin reports, nineteen of the twenty reached an answer and compiled to "
        "SQL, and fifteen reproduced the platform's own result set exactly; of the other five, "
        "four agreed on every value and differed only in row count or label column, and one was not produced. The same "
        "model without the semantic layer, writing SQL directly against the same database, "
        "executed 377 of 425 supported questions and answered 23 of the 75 questions it "
        "should have declined.",
        space_after=12,
    )
    add_para(
        doc,
        "These results should be read with the right scope. AEGIS is not an infinite "
        "natural-language-to-SQL engine, and the thesis does not claim perfect accuracy. "
        "Its contribution is a bounded reporting architecture: if the semantic layer "
        "defines a business concept, the system can map natural language to a safe, "
        "refreshable analytical widget; if the concept is outside the layer, the correct "
        "behavior is to reject or clarify rather than invent an answer.",
        space_after=12,
    )
    add_para(
        doc,
        "The baseline comparison is what gives that claim its force. A third of the "
        "questions the semantic layer cannot express were answered by the unconstrained "
        "model with confident, executable SQL: asked to forecast next month's sales it "
        "summed past months, and asked which customers are likely to churn it counted "
        "past orders. Each answer runs, charts, and addresses a different question than "
        "the one asked. That is the failure mode this architecture makes structurally "
        "unreachable rather than statistically rare, and within this scope AEGIS "
        "demonstrates a practical path toward safer, more auditable natural-language "
        "analytics in institutional dashboard systems.",
        space_after=12,
    )
    add_para(
        doc,
        "Finally, the architecture was shown to be more than a single-schema result. "
        "Carrying it to WooCommerce, an independently authored platform, cost one "
        "declarative semantic-layer module and a bounded compiler generalization, after "
        "which the ported pipeline answered and matched every supported question in its "
        "Study 2 set and refused every boundary one, with the intent parser and safety "
        "layer unchanged (Section 5.7). Portability is thus a per-schema configuration "
        "cost, not a redesign — evidence that the separation of language understanding "
        "from approved query compilation is a property of the architecture rather than of "
        "the nopCommerce deployment.",
        space_after=0,
    )
    page_break(doc)


def references_chapter(doc):
    add_para(doc, "REFERENCES", size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=24)
    for i, (_key, text) in enumerate(REFS, start=1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(10)
        pf.line_spacing = 1.3
        set_hanging_indent(p, 0.4, 0.4)
        r = p.add_run(f"[{i}]  {text}")
        r.font.name = FONT
        r.font.size = Pt(11.5)
