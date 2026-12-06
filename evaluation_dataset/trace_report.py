"""
Print a full, annotated trace of one request through AEGIS, end to end.

It exists to make a single claim inspectable instead of asserted: that the
model only produces a *typed intent*, and that everything after it -- the
resolution, the plan and the SQL -- is derived from that intent by fixed rules,
so the same intent always yields byte-for-byte the same SQL. The trace prints,
in order:

  1. the natural-language request,
  2. the exact system prompt the model is given (built by the parser itself),
  3. the user message (the request verbatim),
  4. the typed intent -- from the committed annotation offline, or from a live
     model call with --live,
  5. the deterministic resolution: outcome and the one-sentence plan,
  6. the compiled SQL, its bound parameters and the compiler's rationale,
  7. a determinism check: steps 5-6 are re-run several times and the SQL is
     asserted identical every time.

Only step 4 involves the model. Offline it is read from the dataset, so the
trace runs with no credentials and no database; it compiles SQL but does not
execute it. Whether that SQL returns the same rows as the host platform's own
report is a separate question, answered by verify_report_differential.py.

Usage:
    # a committed natural-language question by id (no credentials needed)
    python evaluation_dataset/trace_report.py --id NQ001

    # one of nopCommerce's standard admin reports
    python evaluation_dataset/trace_report.py --report "Sales summary by month"

    # an ad-hoc request with a hand-written intent
    python evaluation_dataset/trace_report.py \
        --question "Show me the monthly sales summary" \
        --intent '{"intent_class": "trend", "metric_term": "revenue", "dimension_term": "order_month"}'

    # take the intent from a live model call instead of the annotation (needs .env)
    python evaluation_dataset/trace_report.py --report "Sales summary by month" --live

    --list   prints the report names and a few question ids, then exits.
"""

import argparse
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from aegis.server.intent_parser import IntentParser
from aegis.server.mapper import SemanticMapper
from aegis.server.compiler import SQLCompiler
from aegis.server.explain import explain_plan
from aegis.server.models import IntentObject, Outcome

HERE = os.path.dirname(__file__)
QUESTIONS = os.path.join(HERE, "nopcommerce_500_natural_questions.json")

# nopCommerce's standard admin reports, each with the request a store owner
# would type and the intent that answers it. The intents are the typed output
# the model is expected to return; they let the deterministic half be shown
# without a credentialed model call. Verified against the semantic layer, not
# invented: each resolves to ANSWER and compiles.
REPORT_INTENTS = {
    "Sales summary by month": (
        "Show me the monthly sales summary",
        {"intent_class": "trend", "metric_term": "revenue",
         "dimension_term": "order_month", "confidence": "high",
         "needs_clarification": False},
    ),
    "Bestsellers by amount": (
        "Which products brought in the most revenue?",
        {"intent_class": "ranking", "metric_term": "revenue",
         "dimension_term": "product_name", "sort": "desc",
         "confidence": "high", "needs_clarification": False},
    ),
    "Country sales": (
        "Break down sales by country",
        {"intent_class": "segment", "metric_term": "revenue",
         "dimension_term": "country_name", "confidence": "high",
         "needs_clarification": False},
    ),
}

RULE = "=" * 78
SUB = "-" * 78


def load_questions():
    with open(QUESTIONS) as handle:
        return {q["id"]: q for q in json.load(handle)["questions"]}


def resolve_input(args):
    """Return (question, intent_dict, intent_source) from the CLI arguments."""
    if args.id:
        questions = load_questions()
        if args.id not in questions:
            sys.exit(f"No question with id {args.id!r} in the committed dataset.")
        entry = questions[args.id]
        return entry["prompt"], entry["intent"], f"committed annotation ({args.id})"
    if args.report:
        if args.report not in REPORT_INTENTS:
            sys.exit(
                f"No report {args.report!r}. Known: "
                + ", ".join(repr(name) for name in REPORT_INTENTS)
            )
        question, intent = REPORT_INTENTS[args.report]
        return question, intent, f"report mapping ({args.report})"
    if args.question and args.intent:
        return args.question, json.loads(args.intent), "supplied on the command line"
    sys.exit("Give --id, --report, or both --question and --intent. See --help.")


async def intent_from_model(question, parser):
    """Call the live model and return the typed intent it extracts."""
    intent = await parser.parse(question)
    return intent


def section(title):
    print(f"\n{RULE}\n{title}\n{RULE}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", help="a committed question id, e.g. NQ001")
    ap.add_argument("--report", help="a standard report name (see --list)")
    ap.add_argument("--question", help="an ad-hoc natural-language request")
    ap.add_argument("--intent", help="a JSON intent to pair with --question")
    ap.add_argument("--live", action="store_true",
                    help="extract the intent from a live model call (needs .env)")
    ap.add_argument("--runs", type=int, default=5,
                    help="how many times to re-derive the SQL for the check")
    ap.add_argument("--list", action="store_true",
                    help="list report names and sample question ids, then exit")
    args = ap.parse_args()

    if args.list:
        print("Reports:")
        for name in REPORT_INTENTS:
            print(f"  {name}")
        ids = list(load_questions())
        print(f"\nQuestion ids: {ids[0]} .. {ids[-1]} ({len(ids)} total)")
        return

    question, intent_dict, intent_source = resolve_input(args)

    # The system prompt is built by the parser, so what is printed here is
    # exactly what a live call would send -- not a paraphrase.
    parser = IntentParser(api_key=os.getenv("GROQ_API_KEY", "offline"))

    section("1. NATURAL-LANGUAGE REQUEST")
    print(question)

    section("2. SYSTEM PROMPT GIVEN TO THE MODEL (built by IntentParser)")
    print(parser.system_prompt)

    section("3. USER MESSAGE GIVEN TO THE MODEL")
    print(question)

    if args.live:
        if not os.getenv("GROQ_API_KEY"):
            sys.exit("--live needs GROQ_API_KEY in the environment (.env).")
        intent = asyncio.run(intent_from_model(question, parser))
        intent_source = "live model call"
    else:
        intent = IntentObject(**intent_dict)

    section(f"4. TYPED INTENT THE MODEL RETURNS  [source: {intent_source}]")
    print(json.dumps(intent.model_dump(exclude_none=True), indent=2))
    print("\nThis is the only model-produced value. Everything below is derived")
    print("from it by fixed rules.")

    mapper, compiler = SemanticMapper(), SQLCompiler()

    result = mapper.resolve(intent, question)
    section("5. DETERMINISTIC RESOLUTION (rule-based, no model)")
    print(f"outcome : {result.outcome.value}")
    print(f"plan    : {explain_plan(result.plan)}")

    if result.outcome is not Outcome.ANSWER:
        print(f"\nmessage : {result.message}")
        print("\nNo SQL is produced for a non-ANSWER outcome -- by design.")
        return

    sql, params, rationale = compiler.compile(result.plan)
    section("6. COMPILED SQL (deterministic, read-only)")
    print(sql)
    print(f"\nbound parameters : {params}")
    print("\ncompiler rationale:")
    for step in rationale:
        print(f"  - {step}")

    section(f"7. DETERMINISM CHECK ({args.runs} re-derivations)")
    produced = set()
    for _ in range(args.runs):
        again = mapper.resolve(intent, question)
        again_sql, _, _ = compiler.compile(again.plan)
        produced.add(again_sql)
    if produced == {sql}:
        print(f"Same intent -> identical SQL on all {args.runs} runs. "
              "The intent-to-SQL stage is deterministic.")
    else:
        print(f"NON-DETERMINISTIC: {len(produced)} distinct SQL strings produced.")
        sys.exit(1)


if __name__ == "__main__":
    main()
