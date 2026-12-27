"""
The decision trace, checked on every question that the defense slides use.

The model's form for each question is replayed from the recorded live run
(``nopcommerce_500_live_benchmark_results_luna.json``), so no LLM is called and
these tests say nothing about what the live model returns on a given day.
Everything after the form is the real server code.

By default the database is a stub. Set ``AEGIS_TRACE_DB=1`` to run the queries
on the seeded MySQL database named by the ``MYSQL_*`` variables.
"""

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("LLM_API_KEY", "not-used-in-replay")

import run_demo_server as server
from aegis.server.models import IntentObject

ROOT = Path(__file__).resolve().parents[1]
RECORDED = {
    r["prompt"].lower(): r for r in json.loads(
        (ROOT / "evaluation_dataset/nopcommerce_500_live_benchmark_results_luna.json")
        .read_text(encoding="utf-8"))["results"]
}
USE_DB = os.getenv("AEGIS_TRACE_DB") == "1"

#: question on a slide -> outcome that the slide shows for it
SLIDE_QUESTIONS = {
    "Show product revenue by category.": "answer",
    "Show product revenue by manufacturer.": "answer",
    "Break down average order value by order status.": "answer",
    "Show products priced above 1000.": "answer",
    "Compare DHL and FedEx shipping cost per delivered order.": "clarify",
    "Which supplier delivered late most often?": "reject",
}


class RecordedParser:
    system_prompt = "(recorded run)"

    async def parse(self, query):
        return IntentObject(**RECORDED[query.lower()]["parsed_intent"])


class StubDatabase:
    def execute_query(self, sql, params=None):
        return [{"label": "Row A", "value": 2.0}, {"label": "Row B", "value": 1.0}]


class BrokenDatabase:
    def execute_query(self, sql, params=None):
        raise Exception("Database execution error: connection lost")


class TestDecisionTrace(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server.parser = RecordedParser()
        server.mapper = server.SemanticMapper()
        server.compiler = server.SQLCompiler()
        server.vis_selector = server.VisualizationSelector()
        server.permission_rewriter = server.PermissionRewriter()
        server.widget_registry = server.WidgetRegistry(
            storage_path=os.path.join(folder.name, "widgets.json"))
        server.db_client = server.DatabaseClient() if USE_DB else StubDatabase()
        if USE_DB:
            server.db_client.connect()
            self.addCleanup(server.db_client.disconnect)

    def ask(self, question):
        return asyncio.run(server.process_query(server.QueryRequest(query=question)))

    def statuses(self, response):
        return [s["status"] for s in response.trace["steps"]]

    def test_slide_questions_end_as_the_slides_say(self):
        for question, expected in SLIDE_QUESTIONS.items():
            with self.subTest(question):
                response = self.ask(question)
                self.assertEqual(response.outcome, expected, response.error)
                self.assertEqual(response.trace["outcome"], expected)
                recorded = RECORDED[question.lower()]
                if expected == "answer":
                    self.assertEqual(self.statuses(response), ["done"] * 5)
                    self.assertEqual(response.widget["compiled_sql"], recorded["sql"])
                    if USE_DB:
                        self.assertEqual(len(response.widget["data"]), recorded["row_count"])
                else:
                    self.assertEqual(self.statuses(response),
                                     ["done", expected] + ["skipped"] * 3)
                    self.assertNotIn("sql", [s.stage for s in response.stages])

    def test_sql_parts_add_up_to_the_compiled_sql(self):
        response = self.ask("Show product revenue by category.")
        parts = response.trace["steps"][2]["blocks"][0]["parts"]
        self.assertEqual("\n".join(p["sql"] for p in parts), response.widget["compiled_sql"])
        self.assertEqual([p["kind"] for p in parts],
                         ["dictionary", "joins", "rules", "template"])

    def test_filter_value_is_shown_beside_the_sql(self):
        step = self.ask("Show products priced above 1000.").trace["steps"][2]
        self.assertIn("p.Price > @p0", json.dumps(step))
        self.assertIn("@p0 = 1000", json.dumps(step))

    def test_reject_text_is_short_and_keeps_the_full_list_apart(self):
        trace = self.ask("Which supplier delivered late most often?").trace
        self.assertNotIn("Approved metrics", trace["detail"])
        self.assertIn("supplier", trace["detail"])
        self.assertIn("avg_order_value", trace["approved_names"])

    def test_fault_is_not_shown_as_a_decision(self):
        if USE_DB:
            self.skipTest("uses a broken database stub")
        server.db_client = BrokenDatabase()
        response = self.ask("Show product revenue by category.")
        self.assertEqual(response.trace["label"], "SYSTEM ERROR")
        self.assertEqual(self.statuses(response), ["done"] * 3 + ["failed", "skipped"])

    def test_repeated_request_updates_the_saved_report(self):
        question = "Show product revenue by category."
        self.assertFalse(self.ask(question).is_reused)
        again = self.ask(question)
        self.assertTrue(again.is_reused)
        self.assertEqual(server.widget_registry.count, 1)

    def test_saved_reports_carry_a_trace(self):
        self.ask("Show product revenue by category.")
        widget = asyncio.run(server.list_widgets())["widgets"][0]
        self.assertEqual([s["status"] for s in widget["trace"]["steps"]], ["done"] * 5)

    def test_word_screen_is_not_claimed_where_it_did_not_run(self):
        base = {"intent": {}, "resolution": {}, "mapping": {}, "visualization": {},
                "execution": {"row_count": 1}, "persistence": {"is_reused": False}}
        for rationale, text in ([], "Not run"), (["Passed Post-Compilation Safety Scan"], "Passed"):
            stages = [{"stage": k, "data": v} for k, v in
                      {**base, "sql": {"sql": "SELECT 1", "rationale": rationale}}.items()]
            trace = server.build_trace("q", stages, "answer")
            self.assertIn(text, trace["steps"][3]["blocks"][0]["rows"][0][1])


if __name__ == "__main__":
    unittest.main()
