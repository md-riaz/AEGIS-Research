import sqlite3
from pathlib import Path
from types import SimpleNamespace

from aegis.server.compiler import SQLCompiler
from aegis.server.semantic_layer import METRICS


def test_revenue_empty_sum_is_zero_without_changing_average():
    compiler = SQLCompiler()
    revenue = next(m for m in METRICS if m.id == 'revenue')
    average = next(m for m in METRICS if m.id == 'avg_order_value')
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE orders (OrderTotal REAL)')
    for metric, expected in [(revenue, 0), (average, None)]:
        select = compiler._assemble_select(metric, None).replace('o.OrderTotal', 'OrderTotal')
        assert db.execute(select + ' FROM orders').fetchone()[0] == expected
    db.execute('INSERT INTO orders VALUES (10), (20)')
    select = compiler._assemble_select(revenue, None).replace('o.OrderTotal', 'OrderTotal')
    assert db.execute(select + ' FROM orders').fetchone()[0] == 30
    assert 'COALESCE(SUM' not in compiler._assemble_select(revenue, SimpleNamespace(sql_expr='x', datatype='text'))


def test_ui_has_no_synthetic_kpi_values():
    html = Path('static/index.html').read_text(encoding='utf-8')
    assert 'Math.random()' not in html
    assert '12.4%' not in html
    assert "valObj[key] ?? 'N/A'" in html
