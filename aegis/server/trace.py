"""
AEGIS Decision Trace — the readable log of one request.

Turns the raw pipeline stages that ``run_demo_server.py`` records into the five
steps used to explain AEGIS: the form the model fills, the check of every name,
the assembled SQL, the screened and executed query, and the saved report.

A trace is built for every request, including the ones that end in CLARIFY or
REJECT.  Those are designed outcomes, so the trace shows the step that decided
them and marks the later steps as not reached; a fault is reported separately.

This module only describes what already happened.  It reads recorded stage data
and semantic-layer definitions, and it never influences a decision.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .explain import _OPERATOR_PHRASES
from .semantic_layer import DIMENSIONS, MANDATORY_PREDICATES, METRICS

#: number, title, the architecture stages it covers, who does the work.
STEPS = [
    (1, "The Model Fills a Form", "Stage 1: LLM Intent Parser", "model"),
    (2, "Every Name Is Checked and Given Its Meaning",
     "Stages 2 and 3: Structured Intent Validator, Semantic Mapper", "code"),
    (3, "The Compiler Assembles the SQL",
     "Stages 4 and 5: Permission Rewriter, Query Compiler", "code"),
    (4, "The SQL Is Checked, Run and Shown",
     "Stages 5 and 6: Query Executor, Visualization Selector", "code"),
    (5, "The Report Is Saved with Its Definition", "Stage 7: Widget Engine", "code"),
]

OUTCOMES = {
    "answer": ("ANSWER", "All names are approved. The query was built and run."),
    "clarify": ("CLARIFY", "In scope but unclear. AEGIS asks the user. No SQL was built."),
    "reject": ("REJECT", "Not in the approved definitions. AEGIS says so and stops. No SQL was built."),
    "error": ("SYSTEM ERROR", "Something failed while running. This is not an AEGIS decision."),
}

TASK_CLASSES = {
    "kpi": "One single value",
    "ranking": "Top or bottom items by one measure",
    "trend": "One measure over time",
    "comparison": "One measure, compared side by side",
    "exception": "Records that meet a condition",
    "summary": "An overview of one or more measures",
    "segment": "One measure, split into groups",
    "funnel": "Counts through a series of stages",
    "cohort": "One measure for groups of customers",
    "correlate": "Two values set against each other",
    "tabular": "A list of records",
}

_DEFINITIONS = {obj.id: obj for obj in [*DIMENSIONS, *METRICS]}
_EMPTY = "(empty)"
_FORBIDDEN = "forbidden construct"
_NOT_DEFINED = "Not in the approved definitions"


def build_trace(
    question: str,
    stages: Sequence[Dict[str, Any]],
    outcome: str,
    error: Optional[str] = None,
    saved: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Describe one request as the five explained steps.

    Args:
        question: The user's request text.
        stages: Recorded stages, each with ``stage`` and ``data``.
        outcome: ``answer``, ``clarify``, ``reject`` or ``error``.
        error: The fault message, for ``error`` only.
        saved: A stored widget (``to_dict()`` form) when the trace is rebuilt
            from the dashboard. Its stages were stored before the save itself.

    Returns:
        A JSON-serialisable trace. Steps that did not run are present with
        status ``skipped`` so that a reader sees where the request stopped.
    """
    data = {s["stage"]: s.get("data") or {} for s in stages}
    if saved is not None:
        data.setdefault("execution", {
            "row_count": len(saved.get("data") or []),
            "preview": (saved.get("data") or [])[:10],
        })
        data.setdefault("persistence", {"widget_id": saved.get("widget_id")})

    failed_at = _failed_step(data, error) if outcome == "error" else None
    last_step = {"answer": 5, "error": failed_at}.get(outcome, 2)

    builders = [_step_form, _step_names, _step_sql, _step_run, _step_save]
    steps = []
    for (number, title, covers, actor), build in zip(STEPS, builders):
        step = {"number": number, "title": title, "covers": covers,
                "actor": actor, "status": "done", "received": "",
                "decision": "", "blocks": []}
        if number > last_step:
            step["status"] = "skipped"
            step["decision"] = (
                "Not reached. The request stopped at Step 2, so no SQL was built."
                if failed_at is None else f"Not reached. Step {failed_at} failed.")
        elif number == failed_at:
            step["status"] = "failed"
            step["decision"] = f"Failed: {error}"
        else:
            step.update(build(question, data, outcome))
            if number == last_step and outcome in ("clarify", "reject"):
                step["status"] = outcome
        steps.append(step)

    label, summary = OUTCOMES[outcome]
    return {"question": question, "outcome": outcome, "label": label,
            "summary": summary, **_outcome_detail(data, outcome, error),
            "steps": steps}


def trace_to_text(trace: Dict[str, Any]) -> str:
    """Render the trace as short plain lines for the server log."""
    lines = [f"QUESTION  {trace['question']}"]
    for step in trace["steps"]:
        lines.append(f"  Step {step['number']} [{step['status'].upper()}] "
                     f"{step['title']}: {step['decision']}")
    lines.append(f"OUTCOME   {trace['label']}: {trace['detail'] or trace['summary']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Outcome
# ---------------------------------------------------------------------------

def _outcome_detail(data, outcome, error) -> Dict[str, Any]:
    """The sentence the user needs, with the long vocabulary list split off."""
    resolution = data.get("resolution", {})
    if outcome == "clarify":
        return {"detail_label": "AEGIS asks", "detail": resolution.get("question") or "",
                "options": resolution.get("options") or [], "approved_names": ""}
    if outcome == "reject":
        message = resolution.get("message") or ""
        cuts = [i for i in (message.find(" Approved metrics:"),
                            message.find(" Approved dimensions:")) if i >= 0]
        cut = min(cuts) if cuts else len(message)
        return {"detail_label": "AEGIS says", "detail": message[:cut],
                "options": [], "approved_names": message[cut:].strip()}
    if outcome == "error":
        return {"detail_label": "Error", "detail": error or "Unknown error",
                "options": [], "approved_names": ""}
    return {"detail_label": "AEGIS understood",
            "detail": resolution.get("interpretation") or "",
            "options": [], "approved_names": ""}


def _failed_step(data, error) -> int:
    """The first step whose record is missing, i.e. where the fault happened."""
    if "intent" not in data:
        return 1
    if "resolution" not in data:
        return 2
    if "sql" not in data:
        # The word screen runs inside the compiler but is explained in Step 4.
        return 4 if _FORBIDDEN in (error or "") else 3
    if "visualization" not in data:
        return 4
    return 5


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

def _step_form(question, data, outcome) -> Dict[str, Any]:
    form = data["intent"]
    task = form.get("intent_class")
    measures = form.get("metric_terms") or [form.get("metric_term")]
    rows = [
        ["Task class", task, TASK_CLASSES.get(task, "")],
        ["Measure", _join(measures), _join(_label(m) for m in measures) if any(measures) else "No measure was named"],
        ["Grouping", form.get("dimension_term") or _EMPTY,
         _label(form.get("dimension_term")) or "No grouping was named"],
        ["Time window", form.get("time_term") or _EMPTY,
         "The period asked for" if form.get("time_term") else "No period was asked for"],
        ["Filters", _join(_filter_text(f) for f in form.get("filters") or []),
         "Conditions asked for" if form.get("filters") else "No condition was asked for"],
        ["Confidence", form.get("confidence"),
         "The model's own report of its certainty"],
    ]
    if form.get("sort") or form.get("limit"):
        rows.insert(5, ["Order and limit",
                        _join([form.get("sort"), form.get("limit")]), "Row order and count"])
    if form.get("unmapped_terms"):
        rows.append(["Words not matched", _join(form["unmapped_terms"]),
                     "The model found no approved name for these words"])
    if form.get("needs_clarification"):
        # In CLARIFY the reason is already the question at the top of the log.
        reason = form.get("clarification_reason") if outcome != "clarify" else None
        rows.append(["Unclear?", "yes", reason or "The model marked the request as unclear"])
    blocks = [_table(["Field", "Model's answer", "Meaning"], rows)]
    if form.get("system_prompt"):
        blocks.append({"type": "details",
                       "label": "Instructions sent to the model with the question",
                       "text": form["system_prompt"]})
    return {
        "received": f"The question, with {len(METRICS)} approved measures and "
                    f"{len(DIMENSIONS)} approved groupings."
                    + (f" Model: {form['model']}." if form.get("model") else ""),
        "decision": "The form is filled. It has no field for SQL, a table or a join.",
        "blocks": blocks,
    }


def _step_names(question, data, outcome) -> Dict[str, Any]:
    form = data["intent"]
    resolution = data["resolution"]
    plan = data.get("mapping", {})
    coverage = resolution.get("coverage") or {}
    rows: List[List[str]] = []

    for binding in resolution.get("bindings") or []:
        term, state = binding.get("term"), binding.get("resolution")
        if state == "resolved":
            # The plan can use a declared counterpart of the named measure, for
            # example item amounts instead of order totals. Both are shown.
            used = plan.get("metric") if (
                binding.get("slot") == "metric" and term == form.get("metric_term")
                and plan.get("metric") in _DEFINITIONS) else binding.get("chosen")
            name = term if used == term else f"{term} → {used}"
            rows.append([name, _meaning(used), _expression(used)])
        elif state == "ambiguous":
            rows.append([term, "Could mean: " + _join(
                c["id"] for c in binding.get("candidates") or []), "Not chosen"])
        elif state == "unsupported":
            rows.append([term, _NOT_DEFINED, "Nothing"])

    concepts = coverage.get("unmapped_concepts") or []
    rows += [[c, _NOT_DEFINED, "Nothing"] for c in concepts]
    rows += [[t, "The model could not match this to an approved name", "Nothing"]
             for t in form.get("unmapped_terms") or [] if t not in concepts]

    for f in plan.get("filters") or form.get("filters") or []:
        rows.append([f.get("field"), f"Condition: {_filter_text(f)}",
                     _expression(f.get("field")) or "Nothing"])
    if form.get("time_term"):
        time_range = plan.get("time_range") or {}
        rows.append([form["time_term"], f"Period: {time_range['label']}" if time_range.get("label")
                     else "Time period", "A date condition" if time_range else "Nothing"])

    if outcome == "answer":
        rows.append([plan.get("pattern"), f"Report shape: {TASK_CLASSES.get(plan.get('pattern'), '').lower()}",
                     "A fixed query template"])
        always = _mandatory_in(data.get("sql", {}).get("sql", ""))
        if always:
            rows.append(["(always added)", "Deleted records must not be counted", _join(always)])
        decision = "ANSWER. Every name is approved, so the query can be built."
    elif outcome == "clarify":
        by_model = (form.get("needs_clarification")
                    and resolution.get("question") == form.get("clarification_reason"))
        decision = "CLARIFY. " + (
            "The model marked the form as unclear, and the fixed rule is to ask, not guess."
            if by_model else "The check found a choice only the user can make.")
    else:
        decision = "REJECT. " + _outcome_detail(data, outcome, None)["detail"]

    blocks = [_table(["Name in the form", "Approved business meaning",
                      "What the database will use" if outcome == "answer"
                      else "Approved database expression"], rows)] if rows else []
    notes = plan.get("notes") or []
    if notes:
        blocks.append({"type": "text", "label": "Rule applied", "text": " ".join(notes)})
    if outcome == "answer" and coverage.get("warnings"):
        blocks.append({"type": "text", "label": "Also noted",
                       "text": "; ".join(coverage["warnings"])})
    return {"received": "The form from Step 1.", "decision": decision, "blocks": blocks}


def _step_sql(question, data, outcome) -> Dict[str, Any]:
    sql = data["sql"]
    blocks = [{"type": "sql", "parts": _sql_parts(data)}]
    params = sql.get("params") or {}
    if params:
        blocks.append({"type": "text", "label": "Values kept beside the SQL",
                       "text": ", ".join(f"@{k} = {v}" for k, v in params.items())})
    blocks.append({"type": "text", "label": "Permission Rewriter",
                   "text": "Role “public”: no extra condition added. "
                           "This stage is a design point in the prototype."})
    return {
        "received": "The checked request: "
                    + (data["resolution"].get("interpretation") or "approved names only."),
        "decision": "The SQL is built from approved parts. The model wrote none of it.",
        "blocks": blocks,
    }


def _step_run(question, data, outcome) -> Dict[str, Any]:
    rationale = data["sql"].get("rationale") or []
    run, chart = data["execution"], data.get("visualization", {})
    count = run.get("row_count", 0)
    # Two fixed templates return before the word screen, so it is reported only
    # when the compiler recorded it.
    screened = any("Safety Scan" in line for line in rationale)
    rows = [
        ["1. Screen", "Passed. No forbidden word such as INSERT, UPDATE, DELETE or DROP."
         if screened else "Not run. This fixed template is returned without the word screen."],
        ["2. Run", f"MySQL returned {count} row{'' if count == 1 else 's'}."],
        ["3. Show", f"Drawn as: {str(chart.get('chart_type', 'table')).replace('_', ' ')}. "
                    "The numbers come from the database, not from the model."],
    ]
    blocks = [_table(["Check", "Result"], rows)]
    preview = run.get("preview") or []
    if preview:
        headers = list(preview[0])
        blocks.append({**_table(headers, [[r.get(h) for h in headers] for r in preview]),
                       "caption": f"First {len(preview)} of {count} rows"
                       if count > len(preview) else "All rows returned"})
    return {
        "received": "The SQL from Step 3" + (
            " and its separate values." if data["sql"].get("params") else "."),
        "decision": f"The query ran and the database returned {count} row{'' if count == 1 else 's'}.",
        "blocks": blocks,
    }


def _step_save(question, data, outcome) -> Dict[str, Any]:
    saved = data["persistence"]
    already = saved.get("is_reused")
    answer = {True: "Yes. The one entry is kept and updated.",
              False: "No. A new report is saved."}.get(already, "Yes. This is the saved report.")
    return {
        "received": "The checked request, its SQL and its display settings.",
        "decision": answer.split(". ", 1)[1],
        "blocks": [_table(["Item", "Value"], [
            ["Identifier made from the request", saved.get("widget_id")],
            ["Is this report already saved?", answer],
            ["What is saved", "Definition, checked SQL and display settings"],
        ])],
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _table(headers, rows) -> Dict[str, Any]:
    return {"type": "table", "headers": headers,
            "rows": [["" if c is None else c for c in row] for row in rows]}


def _join(values) -> str:
    return ", ".join(str(v) for v in values if v not in (None, "")) or _EMPTY


def _label(object_id) -> str:
    return _DEFINITIONS[object_id].label if object_id in _DEFINITIONS else ""


def _meaning(object_id) -> str:
    obj = _DEFINITIONS.get(object_id)
    return f"{obj.label}: {obj.description}" if obj else ""


def _expression(object_id) -> str:
    obj = _DEFINITIONS.get(object_id)
    return obj.sql_expr if obj else ""


def _filter_text(f: Dict[str, Any]) -> str:
    value = f.get("value")
    value = _join(value) if isinstance(value, list) else value
    operator = _OPERATOR_PHRASES.get(str(f.get("operator")), f.get("operator"))
    return f"{f.get('field')} {operator} {'' if value is None else value}".strip()


def _mandatory_in(sql: str) -> List[str]:
    return [p for p in MANDATORY_PREDICATES.values() if p in sql]


def _sql_parts(data) -> List[Dict[str, str]]:
    """Split the compiled SQL into clauses and name where each came from."""
    sql, plan = data["sql"].get("sql", ""), data.get("mapping", {})
    if not sql.startswith("SELECT") or "\nUNION" in sql:
        return [{"kind": "template", "sql": sql,
                 "source": "Fixed query template from the semantic layer and compiler"}]

    rules = _mandatory_in(sql)
    conditions = []
    if rules:
        conditions.append(f"Mandatory rules: {', '.join(rules)}")
    if plan.get("filters") or plan.get("time_range") or plan.get("time_rule"):
        conditions.append("Conditions from the checked request")
    pattern = data["sql"].get("template")
    sources = {
        "dictionary": "Dictionary (Step 2): the approved expressions",
        "joins": "Declared join path: found on the fixed map of table links",
        "rules": ". ".join(conditions) or "No condition was needed",
        "template": f"Report template: “{pattern}”",
    }
    starts = [("FROM", "joins"), ("WHERE", "rules"),
              ("GROUP BY", "template"), ("ORDER BY", "template"), ("LIMIT", "template")]
    parts = [{"kind": "dictionary", "sql": ""}]
    for line in sql.splitlines():
        kind = next((k for word, k in starts if line.startswith(word)), parts[-1]["kind"])
        if kind != parts[-1]["kind"]:
            parts.append({"kind": kind, "sql": ""})
        parts[-1]["sql"] += line + "\n"
    return [{**p, "sql": p["sql"].rstrip(), "source": sources[p["kind"]]} for p in parts]
